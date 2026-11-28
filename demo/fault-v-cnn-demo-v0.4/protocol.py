"""FVC1 + little-endian RAM dump + END!, 152 bytes. No reference fallback."""
import struct
FIELDS=('conv_raw','features','dense_raw','logits','prediction')
def decode_packet(packet):
    if len(packet)!=152 or packet[:4]!=b'FVC1' or packet[-4:]!=b'END!': raise ValueError('Invalid CNN UART frame')
    return dict(conv_raw=list(struct.unpack_from('<24i',packet,4)),features=list(struct.unpack_from('<24b',packet,100)),dense_raw=list(struct.unpack_from('<4i',packet,124)),logits=list(struct.unpack_from('<4b',packet,140)),prediction=struct.unpack_from('<I',packet,144)[0])
def compare(actual,expected):
    count=0; total=0
    for k in FIELDS:
        a=actual[k] if k!='prediction' else [actual[k]]; b=expected[k] if k!='prediction' else [expected[k]]
        if len(a)!=len(b):raise ValueError('Shape mismatch: '+k)
        total+=len(b); count+=sum(x==y for x,y in zip(a,b))
    return {'matched':count,'total':total,'passed':count==total}
