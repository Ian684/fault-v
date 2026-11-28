"""FVC4 + GPIO case id + RAM results + END!; 153 bytes."""
import struct
FIELDS=('conv_raw','features','dense_raw','logits','prediction')
def decode_packet(packet,case_id,variant):
    if len(packet)!=153 or packet[:4]!=b'FVC4' or packet[-4:]!=b'END!' or case_id not in range(4) or variant not in (0,1,2) or packet[4]!=case_id+4*variant:raise ValueError('Invalid CNN UART frame or case ID')
    return dict(conv_raw=list(struct.unpack_from('<24i',packet,5)),features=list(struct.unpack_from('<24b',packet,101)),dense_raw=list(struct.unpack_from('<4i',packet,125)),logits=list(struct.unpack_from('<4b',packet,141)),prediction=struct.unpack_from('<I',packet,145)[0])
def compare(actual,expected):
    count=total=0
    for k in FIELDS:
        a=actual[k] if k!='prediction' else [actual[k]];b=expected[k] if k!='prediction' else [expected[k]]
        if len(a)!=len(b):raise ValueError('Shape mismatch: '+k)
        total+=len(b);count+=sum(x==y for x,y in zip(a,b))
    return dict(matched=count,total=total,passed=count==total)
