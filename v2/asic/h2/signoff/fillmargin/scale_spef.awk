# Scale every capacitance in a SPEF by F (ground caps, coupling caps and D_NET totals); resistances unchanged.
# Usage: awk -v F=1.2 -f scale_spef.awk in.spef > out.spef
/^\*D_NET / { $3 = $3 * F; print; next }
/^\*CAP/ { incap = 1; print; next }
/^\*(RES|END|CONN|D_NET)/ { incap = 0 }
incap && NF >= 3 && $1 ~ /^[0-9]+$/ { $NF = $NF * F; print; next }
{ print }
