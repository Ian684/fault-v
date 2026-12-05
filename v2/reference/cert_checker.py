"""Independent certificate checker (G6, E28). Written from spec/cert_theorem.md and numeric_contract.md only; it does
not import the oracle, the streaming runtime, the test generators or anything derived from the RTL.

Certificate format `fv2-cert-v1` (JSON object):
  format, model_sha256, scheme ('pair'|'class'), mode ('class'|'full'), window_end, frames_sha256,
  result   : {certified: bool, class: int, steps: int, logits: [K ints] | null}
  evidence : {xmax: [T], U: [H], h_prefix: [steps ints]}
check(model_bytes, frames, cert) -> (verdict, reason), verdict in ACCEPT | REJECT_UNKNOWN | REJECT_TAMPERED | REJECT_INVALID.
frames: T x C int array of the window's last-layer frames, oldest first (frame-major features f*C + c).
ACCEPT means: every claim in the certificate is re-derived exactly, and (if certified) the claimed class is guaranteed
by Theorem C to equal the full computation's argmax (lowest index on ties).
"""
import hashlib
import json

FORMAT = "fv2-cert-v1"


def _rq(acc, M, sh):
    """relu(rqnt8(acc, M, sh)) from the contract: exact product, round half away from zero by magnitude, clamp, ReLU."""
    p = acc * M
    mag = -p if p < 0 else p
    if sh > 0:
        mag = (mag + (1 << (sh - 1))) >> sh
    v = -mag if p < 0 else mag
    v = max(-128, min(127, v))
    return max(0, v)


def _argmax(z):
    best = 0
    for k in range(1, len(z)):
        if z[k] > z[best]:
            best = k
    return best


def _frames_bytes(frames):
    return b"".join(int(v & 0xFF).to_bytes(1, "little") for row in frames for v in row)


def frames_sha256(frames):
    return hashlib.sha256(_frames_bytes(frames)).hexdigest()


def _test(scheme, W2, B2, lo, hi):
    """Certified class under the box [lo, hi] (exact extrema, strict), or None."""
    K, H = len(W2), len(lo)
    found = None
    for k in range(K):
        ok = True
        for m in range(K):
            if m == k:
                continue
            if scheme == "pair":
                L = B2[k] - B2[m]
                for j in range(H):
                    d = W2[k][j] - W2[m][j]
                    L += min(d * lo[j], d * hi[j])
                ok = ok and L > 0
            else:
                lk = B2[k] + sum(min(W2[k][j] * lo[j], W2[k][j] * hi[j]) for j in range(H))
                hm = B2[m] + sum(max(W2[m][j] * lo[j], W2[m][j] * hi[j]) for j in range(H))
                ok = ok and lk > hm
        if ok:
            if found is not None:
                return "AMBIGUOUS"          # impossible for a sound box test; treated as invalid
            found = k
    return found


def check(model_bytes, frames, cert):
    try:
        if not isinstance(cert, dict) or cert.get("format") != FORMAT:
            return "REJECT_UNKNOWN", "format"
        if cert.get("model_sha256") != hashlib.sha256(model_bytes).hexdigest():
            return "REJECT_UNKNOWN", "model"
        scheme, mode = cert.get("scheme"), cert.get("mode")
        if scheme not in ("pair", "class") or mode not in ("class", "full"):
            return "REJECT_UNKNOWN", "scheme/mode"
        m = json.loads(model_bytes)
        W1, B1 = m["fc1"]["weight"], m["fc1"]["bias"]
        M1, S1 = m["fc1"]["M"], m["fc1"]["shift"]
        W2, B2 = m["fc2"]["weight"], m["fc2"]["bias"]
        H, K = len(W1), len(W2)
        T = len(frames)
        C = len(frames[0])
        if cert.get("frames_sha256") != frames_sha256(frames):
            return "REJECT_TAMPERED", "frames"
        ev, res = cert["evidence"], cert["result"]
        # evidence: frame maxima, upper bounds, exact hidden prefix
        xmax = [max(fr) for fr in frames]
        if ev["xmax"] != xmax:
            return "REJECT_TAMPERED", "xmax"
        U = []
        for j in range(H):
            pos = [sum(max(0, W1[j][f * C + c]) for c in range(C)) for f in range(T)]
            U.append(_rq(B1[j] + sum(xmax[f] * pos[f] for f in range(T)), M1, S1))
        if ev["U"] != U:
            return "REJECT_TAMPERED", "U"
        feat = [frames[f][c] for f in range(T) for c in range(C)]
        h = [_rq(B1[j] + sum(W1[j][i] * feat[i] for i in range(len(feat))), M1, S1) for j in range(H)]
        s = res["steps"]
        if not isinstance(s, int) or not 0 <= s <= H or len(ev["h_prefix"]) != s:
            return "REJECT_INVALID", "steps"
        if ev["h_prefix"] != h[:s]:
            return "REJECT_TAMPERED", "h_prefix"
        if any(not 0 <= h[j] <= U[j] for j in range(H)):
            return "REJECT_INVALID", "Lemma 1 (h within [0, U])"
        z = [B2[k] + sum(W2[k][j] * h[j] for j in range(H)) for k in range(K)]
        if res["certified"]:
            lo = h[:s] + [0] * (H - s)
            hi = h[:s] + U[s:]
            got = _test(scheme, W2, B2, lo, hi)
            if got != res["class"]:
                return "REJECT_TAMPERED", "certificate test"
            if res["logits"] is not None and res["logits"] != z:
                return "REJECT_TAMPERED", "logits"
        else:
            if res["logits"] != z:
                return "REJECT_TAMPERED", "logits (uncertified result needs exact logits)"
            if res["class"] != _argmax(z):
                return "REJECT_TAMPERED", "class"
        return "ACCEPT", "ok"
    except (KeyError, TypeError, IndexError, ValueError) as e:
        return "REJECT_INVALID", f"malformed: {e!r}"
