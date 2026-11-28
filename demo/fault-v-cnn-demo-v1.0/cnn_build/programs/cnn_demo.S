.section .text
.globl _start
_start:
    lui x21, 0x10000
    addi x21, x21, 0
    lui x18, 0x20000
    addi x18, x18, 516
    lw x17, 0(x18)
    andi x17, x17, 15
    sw x17, 1792(x21)
    andi x16, x17, 3
    lui x10, 0x8080
    addi x10, x10, 1028
    sw x10, 64(x21)
    lui x10, 0xfafa0
    addi x10, x10, 1028
    sw x10, 68(x21)
    lui x10, 0x6060
    addi x10, x10, 0
    sw x10, 72(x21)
    lui x10, 0xa0b0
    addi x10, x10, -1029
    sw x10, 76(x21)
    lui x10, 0x10
    addi x10, x10, -1029
    sw x10, 80(x21)
    addi x10, x0, 0
    sw x10, 84(x21)
    addi x10, x0, 0
    sw x10, 88(x21)
    addi x10, x0, 0
    sw x10, 92(x21)
    addi x10, x0, 0
    sw x10, 96(x21)
    addi x10, x0, 0
    sw x10, 100(x21)
    addi x10, x0, 0
    sw x10, 104(x21)
    addi x10, x0, 0
    sw x10, 108(x21)
    addi x10, x0, 0
    sw x10, 112(x21)
    addi x10, x0, 0
    sw x10, 116(x21)
    addi x10, x0, 0
    sw x10, 120(x21)
    addi x10, x0, 0
    sw x10, 124(x21)
    addi x10, x0, 0
    sw x10, 128(x21)
    addi x10, x0, 0
    sw x10, 132(x21)
    addi x10, x0, 0
    sw x10, 136(x21)
    addi x10, x0, 0
    sw x10, 140(x21)
    lui x10, 0x40
    addi x10, x10, 1
    sw x10, 144(x21)
    lui x10, 0x40
    addi x10, x10, 1
    sw x10, 148(x21)
    lui x10, 0x40
    addi x10, x10, 1
    sw x10, 152(x21)
    addi x10, x0, 0
    sw x10, 156(x21)
    lui x10, 0xfff70
    addi x10, x10, -261
    sw x10, 384(x21)
    lui x10, 0xfc010
    addi x10, x10, -1282
    sw x10, 388(x21)
    lui x10, 0xf7fb0
    addi x10, x10, -263
    sw x10, 392(x21)
    lui x10, 0x1f70
    addi x10, x10, -770
    sw x10, 396(x21)
    lui x10, 0xfc00f
    addi x10, x10, 2044
    sw x10, 400(x21)
    lui x10, 0xfafa0
    addi x10, x10, -263
    sw x10, 404(x21)
    lui x10, 0x10f90
    addi x10, x10, -740
    sw x10, 408(x21)
    lui x10, 0xff0ff
    addi x10, x10, 1789
    sw x10, 412(x21)
    lui x10, 0xf8ff1
    addi x10, x10, 1269
    sw x10, 416(x21)
    lui x10, 0x10f80
    addi x10, x10, 276
    sw x10, 420(x21)
    lui x10, 0xa11f
    addi x10, x10, 1797
    sw x10, 424(x21)
    lui x10, 0xf70c2
    addi x10, x10, -522
    sw x10, 428(x21)
    lui x10, 0x1141
    addi x10, x10, 2
    sw x10, 432(x21)
    lui x10, 0x12fe1
    addi x10, x10, 16
    sw x10, 436(x21)
    lui x10, 0x11170
    addi x10, x10, -1006
    sw x10, 440(x21)
    lui x10, 0xfb141
    addi x10, x10, 764
    sw x10, 444(x21)
    lui x10, 0xdfc1
    addi x10, x10, 781
    sw x10, 448(x21)
    lui x10, 0x11110
    addi x10, x10, -1520
    sw x10, 452(x21)
    lui x10, 0xf0fef
    addi x10, x10, 1510
    sw x10, 456(x21)
    lui x10, 0xf3f30
    addi x10, x10, 245
    sw x10, 460(x21)
    lui x10, 0xfff2f
    addi x10, x10, 512
    sw x10, 464(x21)
    lui x10, 0xf4fdf
    addi x10, x10, 497
    sw x10, 468(x21)
    lui x10, 0xedf40
    addi x10, x10, -15
    sw x10, 472(x21)
    lui x10, 0xfeebf
    addi x10, x10, -1280
    sw x10, 476(x21)
    addi x10, x0, 0
    sw x10, 480(x21)
    addi x10, x0, 0
    sw x10, 484(x21)
    addi x10, x0, 0
    sw x10, 488(x21)
    addi x10, x0, 0
    sw x10, 492(x21)
    addi x10, x0, 0
    sw x10, 496(x21)
    addi x10, x0, 0
    sw x10, 500(x21)
    addi x10, x0, 0
    sw x10, 504(x21)
    addi x10, x0, 0
    sw x10, 508(x21)
    addi x10, x0, 1604
    sw x10, 512(x21)
    lui x10, 0xfffff
    addi x10, x10, 1282
    sw x10, 516(x21)
    addi x10, x0, -1694
    sw x10, 520(x21)
    lui x10, 0x1
    addi x10, x10, -1192
    sw x10, 524(x21)
    lui x10, 0x60
    addi x10, x10, 1
    sw x10, 528(x21)
    lui x10, 0x60
    addi x10, x10, 1
    sw x10, 532(x21)
    lui x10, 0x60
    addi x10, x10, 1
    sw x10, 536(x21)
    lui x10, 0x60
    addi x10, x10, 1
    sw x10, 540(x21)
    addi x10, x0, 0
    beq x16, x10, case0
    addi x10, x0, 1
    beq x16, x10, case1
    addi x10, x0, 2
    beq x16, x10, case2
    jal x0, case3
case0:
    lui x10, 0xefefe
    addi x10, x10, 1528
    sw x10, 0(x21)
    lui x10, 0x9eb0
    addi x10, x10, -1302
    sw x10, 4(x21)
    lui x10, 0x1b062
    addi x10, x10, -1287
    sw x10, 8(x21)
    lui x10, 0x11e1
    addi x10, x10, 1302
    sw x10, 12(x21)
    lui x10, 0xe40a0
    addi x10, x10, -2029
    sw x10, 16(x21)
    jal x0, compute
case1:
    lui x10, 0x56135
    addi x10, x10, 735
    sw x10, 0(x21)
    lui x10, 0xc604
    addi x10, x10, -1975
    sw x10, 4(x21)
    lui x10, 0xb122d
    addi x10, x10, -171
    sw x10, 8(x21)
    lui x10, 0xc7b8b
    addi x10, x10, 493
    sw x10, 12(x21)
    lui x10, 0x28b1f
    addi x10, x10, 1957
    sw x10, 16(x21)
    jal x0, compute
case2:
    lui x10, 0x16a9c
    addi x10, x10, 1480
    sw x10, 0(x21)
    lui x10, 0x3d446
    addi x10, x10, 1005
    sw x10, 4(x21)
    lui x10, 0xbd03f
    addi x10, x10, -1973
    sw x10, 8(x21)
    lui x10, 0x22f0f
    addi x10, x10, -297
    sw x10, 12(x21)
    lui x10, 0xc9171
    addi x10, x10, -1496
    sw x10, 16(x21)
    jal x0, compute
case3:
    lui x10, 0xd041
    addi x10, x10, -1531
    sw x10, 0(x21)
    lui x10, 0xf70f0
    addi x10, x10, -502
    sw x10, 4(x21)
    lui x10, 0x9b67f
    addi x10, x10, 516
    sw x10, 8(x21)
    lui x10, 0xf55
    addi x10, x10, -84
    sw x10, 12(x21)
    lui x10, 0xcf50
    addi x10, x10, 1785
    sw x10, 16(x21)
    jal x0, compute
compute:
    andi x10, x17, 12
    beq x10, x0, rv_start
    addi x11, x0, 4
    beq x10, x11, custom_start
    addi x11, x0, 8
    beq x10, x11, stream_start
    jal x0, stream_fail
rv_start:
    lui x21, 0x10000
    addi x21, x21, 0
    lui x18, 0x10000
    addi x18, x18, 0
    lui x26, 0x10001
    addi x26, x26, 0
    lui x27, 0x10001
    addi x27, x27, -2048
    addi x20, x0, 8
rv_conv_position:
    lui x19, 0x10000
    addi x19, x19, 64
    lui x28, 0x10000
    addi x28, x28, 128
    lui x29, 0x10000
    addi x29, x29, 144
    addi x23, x0, 3
rv_conv_channel:
    lw x22, 0(x28)
    lb x10, 0(x18)
    lb x11, 0(x19)
    xor x5, x10, x11
    bge x10, x0, rv_mul_1a
    sub x10, x0, x10
rv_mul_1a:
    bge x11, x0, rv_mul_1b
    sub x11, x0, x11
rv_mul_1b:
    addi x6, x0, 0
rv_mul_1loop:
    beq x11, x0, rv_mul_1done
    andi x7, x11, 1
    beq x7, x0, rv_mul_1skip
    add x6, x6, x10
rv_mul_1skip:
    slli x10, x10, 1
    srli x11, x11, 1
    jal x0, rv_mul_1loop
rv_mul_1done:
    bge x5, x0, rv_mul_1positive
    sub x6, x0, x6
rv_mul_1positive:
    addi x10, x6, 0
    add x22, x22, x10
    lb x10, 1(x18)
    lb x11, 1(x19)
    xor x5, x10, x11
    bge x10, x0, rv_mul_2a
    sub x10, x0, x10
rv_mul_2a:
    bge x11, x0, rv_mul_2b
    sub x11, x0, x11
rv_mul_2b:
    addi x6, x0, 0
rv_mul_2loop:
    beq x11, x0, rv_mul_2done
    andi x7, x11, 1
    beq x7, x0, rv_mul_2skip
    add x6, x6, x10
rv_mul_2skip:
    slli x10, x10, 1
    srli x11, x11, 1
    jal x0, rv_mul_2loop
rv_mul_2done:
    bge x5, x0, rv_mul_2positive
    sub x6, x0, x6
rv_mul_2positive:
    addi x10, x6, 0
    add x22, x22, x10
    lb x10, 2(x18)
    lb x11, 2(x19)
    xor x5, x10, x11
    bge x10, x0, rv_mul_3a
    sub x10, x0, x10
rv_mul_3a:
    bge x11, x0, rv_mul_3b
    sub x11, x0, x11
rv_mul_3b:
    addi x6, x0, 0
rv_mul_3loop:
    beq x11, x0, rv_mul_3done
    andi x7, x11, 1
    beq x7, x0, rv_mul_3skip
    add x6, x6, x10
rv_mul_3skip:
    slli x10, x10, 1
    srli x11, x11, 1
    jal x0, rv_mul_3loop
rv_mul_3done:
    bge x5, x0, rv_mul_3positive
    sub x6, x0, x6
rv_mul_3positive:
    addi x10, x6, 0
    add x22, x22, x10
    lb x10, 3(x18)
    lb x11, 3(x19)
    xor x5, x10, x11
    bge x10, x0, rv_mul_4a
    sub x10, x0, x10
rv_mul_4a:
    bge x11, x0, rv_mul_4b
    sub x11, x0, x11
rv_mul_4b:
    addi x6, x0, 0
rv_mul_4loop:
    beq x11, x0, rv_mul_4done
    andi x7, x11, 1
    beq x7, x0, rv_mul_4skip
    add x6, x6, x10
rv_mul_4skip:
    slli x10, x10, 1
    srli x11, x11, 1
    jal x0, rv_mul_4loop
rv_mul_4done:
    bge x5, x0, rv_mul_4positive
    sub x6, x0, x6
rv_mul_4positive:
    addi x10, x6, 0
    add x22, x22, x10
    lb x10, 4(x18)
    lb x11, 4(x19)
    xor x5, x10, x11
    bge x10, x0, rv_mul_5a
    sub x10, x0, x10
rv_mul_5a:
    bge x11, x0, rv_mul_5b
    sub x11, x0, x11
rv_mul_5b:
    addi x6, x0, 0
rv_mul_5loop:
    beq x11, x0, rv_mul_5done
    andi x7, x11, 1
    beq x7, x0, rv_mul_5skip
    add x6, x6, x10
rv_mul_5skip:
    slli x10, x10, 1
    srli x11, x11, 1
    jal x0, rv_mul_5loop
rv_mul_5done:
    bge x5, x0, rv_mul_5positive
    sub x6, x0, x6
rv_mul_5positive:
    addi x10, x6, 0
    add x22, x22, x10
    lb x10, 5(x18)
    lb x11, 5(x19)
    xor x5, x10, x11
    bge x10, x0, rv_mul_6a
    sub x10, x0, x10
rv_mul_6a:
    bge x11, x0, rv_mul_6b
    sub x11, x0, x11
rv_mul_6b:
    addi x6, x0, 0
rv_mul_6loop:
    beq x11, x0, rv_mul_6done
    andi x7, x11, 1
    beq x7, x0, rv_mul_6skip
    add x6, x6, x10
rv_mul_6skip:
    slli x10, x10, 1
    srli x11, x11, 1
    jal x0, rv_mul_6loop
rv_mul_6done:
    bge x5, x0, rv_mul_6positive
    sub x6, x0, x6
rv_mul_6positive:
    addi x10, x6, 0
    add x22, x22, x10
    sw x22, 0(x27)
    lw x25, 0(x29)
    addi x10, x22, 0
    slli x11, x25, 16
    srai x11, x11, 16
    xor x5, x10, x11
    bge x10, x0, rv_mul_7a
    sub x10, x0, x10
rv_mul_7a:
    bge x11, x0, rv_mul_7b
    sub x11, x0, x11
rv_mul_7b:
    addi x6, x0, 0
rv_mul_7loop:
    beq x11, x0, rv_mul_7done
    andi x7, x11, 1
    beq x7, x0, rv_mul_7skip
    add x6, x6, x10
rv_mul_7skip:
    slli x10, x10, 1
    srli x11, x11, 1
    jal x0, rv_mul_7loop
rv_mul_7done:
    bge x5, x0, rv_mul_7positive
    sub x6, x0, x6
rv_mul_7positive:
    addi x10, x6, 0
    srli x12, x25, 16
    andi x12, x12, 31
    slli x13, x25, 3
    srai x13, x13, 24
    srai x14, x10, 31
    bge x10, x0, rv_round_8abs
    sub x10, x0, x10
rv_round_8abs:
    beq x12, x0, rv_round_8shift
    addi x16, x12, -1
    addi x15, x0, 1
    sll x15, x15, x16
    add x10, x10, x15
rv_round_8shift:
    srl x10, x10, x12
    bge x14, x0, rv_round_8pos
    sub x10, x0, x10
rv_round_8pos:
    add x10, x10, x13
    addi x5, x0, -128
    bge x10, x5, rv_clip_9high
    addi x10, x0, -128
    jal x0, rv_clip_9end
rv_clip_9high:
    addi x5, x0, 127
    bge x5, x10, rv_clip_9end
    addi x10, x0, 127
rv_clip_9end:
    bge x10, x0, rv_relu_10
    addi x10, x0, 0
rv_relu_10:
    sb x10, 0(x26)
    addi x19, x19, 6
    addi x28, x28, 4
    addi x29, x29, 4
    addi x27, x27, 4
    addi x26, x26, 1
    addi x23, x23, -1
    bne x23, x0, rv_conv_channel
    addi x18, x18, 2
    addi x20, x20, -1
    bne x20, x0, rv_conv_position
    lui x19, 0x10000
    addi x19, x19, 384
    lui x28, 0x10000
    addi x28, x28, 512
    lui x29, 0x10000
    addi x29, x29, 528
    lui x26, 0x10001
    addi x26, x26, 256
    lui x27, 0x10001
    addi x27, x27, -1792
    addi x20, x0, 4
rv_fc_neuron:
    lui x18, 0x10001
    addi x18, x18, 0
    lw x22, 0(x28)
    addi x23, x0, 24
rv_fc_inner:
    lb x10, 0(x18)
    lb x11, 0(x19)
    xor x5, x10, x11
    bge x10, x0, rv_mul_11a
    sub x10, x0, x10
rv_mul_11a:
    bge x11, x0, rv_mul_11b
    sub x11, x0, x11
rv_mul_11b:
    addi x6, x0, 0
rv_mul_11loop:
    beq x11, x0, rv_mul_11done
    andi x7, x11, 1
    beq x7, x0, rv_mul_11skip
    add x6, x6, x10
rv_mul_11skip:
    slli x10, x10, 1
    srli x11, x11, 1
    jal x0, rv_mul_11loop
rv_mul_11done:
    bge x5, x0, rv_mul_11positive
    sub x6, x0, x6
rv_mul_11positive:
    addi x10, x6, 0
    add x22, x22, x10
    addi x18, x18, 1
    addi x19, x19, 1
    addi x23, x23, -1
    bne x23, x0, rv_fc_inner
    sw x22, 0(x27)
    lw x25, 0(x29)
    addi x10, x22, 0
    slli x11, x25, 16
    srai x11, x11, 16
    xor x5, x10, x11
    bge x10, x0, rv_mul_12a
    sub x10, x0, x10
rv_mul_12a:
    bge x11, x0, rv_mul_12b
    sub x11, x0, x11
rv_mul_12b:
    addi x6, x0, 0
rv_mul_12loop:
    beq x11, x0, rv_mul_12done
    andi x7, x11, 1
    beq x7, x0, rv_mul_12skip
    add x6, x6, x10
rv_mul_12skip:
    slli x10, x10, 1
    srli x11, x11, 1
    jal x0, rv_mul_12loop
rv_mul_12done:
    bge x5, x0, rv_mul_12positive
    sub x6, x0, x6
rv_mul_12positive:
    addi x10, x6, 0
    srli x12, x25, 16
    andi x12, x12, 31
    slli x13, x25, 3
    srai x13, x13, 24
    srai x14, x10, 31
    bge x10, x0, rv_round_13abs
    sub x10, x0, x10
rv_round_13abs:
    beq x12, x0, rv_round_13shift
    addi x16, x12, -1
    addi x15, x0, 1
    sll x15, x15, x16
    add x10, x10, x15
rv_round_13shift:
    srl x10, x10, x12
    bge x14, x0, rv_round_13pos
    sub x10, x0, x10
rv_round_13pos:
    add x10, x10, x13
    addi x5, x0, -128
    bge x10, x5, rv_clip_14high
    addi x10, x0, -128
    jal x0, rv_clip_14end
rv_clip_14high:
    addi x5, x0, 127
    bge x5, x10, rv_clip_14end
    addi x10, x0, 127
rv_clip_14end:
    sb x10, 0(x26)
    addi x28, x28, 4
    addi x29, x29, 4
    addi x26, x26, 1
    addi x27, x27, 4
    addi x20, x20, -1
    bne x20, x0, rv_fc_neuron
    lui x18, 0x10001
    addi x18, x18, 256
    lb x22, 0(x18)
    addi x24, x0, 0
    addi x20, x0, 1
    addi x23, x0, 4
rv_argmax:
    add x19, x18, x20
    lb x10, 0(x19)
    bge x22, x10, rv_argmax_skip
    addi x22, x10, 0
    addi x24, x20, 0
rv_argmax_skip:
    addi x20, x20, 1
    bne x20, x23, rv_argmax
    lui x19, 0x10001
    addi x19, x19, 272
    sw x24, 0(x19)
rv_end:
    jal x0, report
custom_start:
    lui x21, 0x10000
    addi x21, x21, 0
    lui x18, 0x10000
    addi x18, x18, 0
    lui x26, 0x10001
    addi x26, x26, 0
    lui x27, 0x10001
    addi x27, x27, -2048
    addi x20, x0, 8
custom_conv_position:
    lui x19, 0x10000
    addi x19, x19, 64
    lui x28, 0x10000
    addi x28, x28, 128
    lui x29, 0x10000
    addi x29, x29, 144
    addi x23, x0, 3
custom_conv_channel:
    lw x22, 0(x28)
    addi x24, x0, 0
    lbu x10, 0(x18)
    or x24, x24, x10
    lbu x10, 1(x18)
    slli x10, x10, 8
    or x24, x24, x10
    lbu x10, 2(x18)
    slli x10, x10, 16
    or x24, x24, x10
    lbu x10, 3(x18)
    slli x10, x10, 24
    or x24, x24, x10
    addi x25, x0, 0
    lbu x10, 0(x19)
    or x25, x25, x10
    lbu x10, 1(x19)
    slli x10, x10, 8
    or x25, x25, x10
    lbu x10, 2(x19)
    slli x10, x10, 16
    or x25, x25, x10
    lbu x10, 3(x19)
    slli x10, x10, 24
    or x25, x25, x10
    .insn r 0x0b, 0, 1, x22, x24, x25 # DOT4ACC
    addi x24, x0, 0
    lbu x10, 4(x18)
    or x24, x24, x10
    lbu x10, 5(x18)
    slli x10, x10, 8
    or x24, x24, x10
    addi x25, x0, 0
    lbu x10, 4(x19)
    or x25, x25, x10
    lbu x10, 5(x19)
    slli x10, x10, 8
    or x25, x25, x10
    .insn r 0x0b, 0, 1, x22, x24, x25 # DOT4ACC
    sw x22, 0(x27)
    lw x25, 0(x29)
    .insn r 0x0b, 4, 1, x24, x22, x25 # RQNT8
    bge x24, x0, custom_relu_15
    addi x24, x0, 0
custom_relu_15:
    sb x24, 0(x26)
    addi x19, x19, 6
    addi x28, x28, 4
    addi x29, x29, 4
    addi x27, x27, 4
    addi x26, x26, 1
    addi x23, x23, -1
    bne x23, x0, custom_conv_channel
    addi x18, x18, 2
    addi x20, x20, -1
    bne x20, x0, custom_conv_position
    lui x19, 0x10000
    addi x19, x19, 384
    lui x28, 0x10000
    addi x28, x28, 512
    lui x29, 0x10000
    addi x29, x29, 528
    lui x26, 0x10001
    addi x26, x26, 256
    lui x27, 0x10001
    addi x27, x27, -1792
    addi x20, x0, 4
custom_fc_neuron:
    lui x18, 0x10001
    addi x18, x18, 0
    lw x22, 0(x28)
    addi x23, x0, 6
custom_fc_inner:
    lw x24, 0(x18)
    lw x25, 0(x19)
    .insn r 0x0b, 0, 1, x22, x24, x25 # DOT4ACC
    addi x18, x18, 4
    addi x19, x19, 4
    addi x23, x23, -1
    bne x23, x0, custom_fc_inner
    sw x22, 0(x27)
    lw x25, 0(x29)
    .insn r 0x0b, 4, 1, x24, x22, x25 # RQNT8
    sb x24, 0(x26)
    addi x28, x28, 4
    addi x29, x29, 4
    addi x26, x26, 1
    addi x27, x27, 4
    addi x20, x20, -1
    bne x20, x0, custom_fc_neuron
    lui x18, 0x10001
    addi x18, x18, 256
    lb x22, 0(x18)
    addi x24, x0, 0
    addi x20, x0, 1
    addi x23, x0, 4
custom_argmax:
    add x19, x18, x20
    lb x10, 0(x19)
    bge x22, x10, custom_argmax_skip
    addi x22, x10, 0
    addi x24, x20, 0
custom_argmax_skip:
    addi x20, x20, 1
    bne x20, x23, custom_argmax
    lui x19, 0x10001
    addi x19, x19, 272
    sw x24, 0(x19)
custom_end:
    jal x0, report
stream_start:
    lui x21, 0x10000
    addi x21, x21, 0
    lui x18, 0x10000
    addi x18, x18, 0
    lui x26, 0x10001
    addi x26, x26, 0
    lui x27, 0x10001
    addi x27, x27, -2048
    addi x20, x0, 8
stream_conv_conv_position:
    lui x19, 0x10000
    addi x19, x19, 64
    lui x28, 0x10000
    addi x28, x28, 128
    lui x29, 0x10000
    addi x29, x29, 144
    addi x23, x0, 3
stream_conv_conv_channel:
    lw x22, 0(x28)
    addi x24, x0, 0
    lbu x10, 0(x18)
    or x24, x24, x10
    lbu x10, 1(x18)
    slli x10, x10, 8
    or x24, x24, x10
    lbu x10, 2(x18)
    slli x10, x10, 16
    or x24, x24, x10
    lbu x10, 3(x18)
    slli x10, x10, 24
    or x24, x24, x10
    addi x25, x0, 0
    lbu x10, 0(x19)
    or x25, x25, x10
    lbu x10, 1(x19)
    slli x10, x10, 8
    or x25, x25, x10
    lbu x10, 2(x19)
    slli x10, x10, 16
    or x25, x25, x10
    lbu x10, 3(x19)
    slli x10, x10, 24
    or x25, x25, x10
    .insn r 0x0b, 0, 1, x22, x24, x25 # DOT4ACC
    addi x24, x0, 0
    lbu x10, 4(x18)
    or x24, x24, x10
    lbu x10, 5(x18)
    slli x10, x10, 8
    or x24, x24, x10
    addi x25, x0, 0
    lbu x10, 4(x19)
    or x25, x25, x10
    lbu x10, 5(x19)
    slli x10, x10, 8
    or x25, x25, x10
    .insn r 0x0b, 0, 1, x22, x24, x25 # DOT4ACC
    sw x22, 0(x27)
    lw x25, 0(x29)
    .insn r 0x0b, 4, 1, x24, x22, x25 # RQNT8
    bge x24, x0, stream_conv_relu_16
    addi x24, x0, 0
stream_conv_relu_16:
    sb x24, 0(x26)
    addi x19, x19, 6
    addi x28, x28, 4
    addi x29, x29, 4
    addi x27, x27, 4
    addi x26, x26, 1
    addi x23, x23, -1
    bne x23, x0, stream_conv_conv_channel
    addi x18, x18, 2
    addi x20, x20, -1
    bne x20, x0, stream_conv_conv_position
    lui x28, 0x20000
    addi x28, x28, 768
    lui x29, 0x10001
    addi x29, x29, 0
    sw x29, 8(x28)
    addi x29, x0, 0
    sw x29, 12(x28)
    lui x29, 0x10010
    addi x29, x29, 0
    sw x29, 16(x28)
    addi x29, x0, 6
    sw x29, 20(x28)
    addi x29, x0, 1
    sw x29, 0(x28)
    lui x28, 0x20000
    addi x28, x28, 768
stream_dma:
    lw x29, 4(x28)
    andi x30, x29, 1
    bne x30, x0, stream_dma
    addi x30, x0, 2
    beq x29, x30, stream_dma_status
    jal x0, stream_fail
stream_dma_status:
    lw x29, 24(x28)
    addi x30, x0, 6
    beq x29, x30, stream_dma_progress
    jal x0, stream_fail
stream_dma_progress:
    lui x28, 0x20000
    addi x28, x28, 1024
    lui x29, 0x10010
    addi x29, x29, 0
    sw x29, 8(x28)
    lui x29, 0x10000
    addi x29, x29, 384
    sw x29, 12(x28)
    lui x29, 0x10000
    addi x29, x29, 1536
    sw x29, 16(x28)
    addi x29, x0, 6
    sw x29, 20(x28)
    addi x29, x0, 1
    sw x29, 0(x28)
    lui x28, 0x20000
    addi x28, x28, 1024
stream_acc_0:
    lw x29, 4(x28)
    andi x30, x29, 1
    bne x30, x0, stream_acc_0
    addi x30, x0, 2
    beq x29, x30, stream_acc_0_status
    jal x0, stream_fail
stream_acc_0_status:
    lw x29, 24(x28)
    addi x30, x0, 6
    beq x29, x30, stream_acc_0_progress
    jal x0, stream_fail
stream_acc_0_progress:
    lui x18, 0x10000
    addi x18, x18, 1536
    lw x22, 0(x18)
    lui x18, 0x10000
    addi x18, x18, 512
    lw x10, 0(x18)
    add x22, x22, x10
    lui x18, 0x10001
    addi x18, x18, -1792
    sw x22, 0(x18)
    lui x18, 0x10000
    addi x18, x18, 528
    lw x25, 0(x18)
    .insn r 0x0b, 4, 1, x24, x22, x25 # RQNT8
    lui x18, 0x10001
    addi x18, x18, 256
    sb x24, 0(x18)
    lui x28, 0x20000
    addi x28, x28, 1024
    lui x29, 0x10010
    addi x29, x29, 0
    sw x29, 8(x28)
    lui x29, 0x10000
    addi x29, x29, 408
    sw x29, 12(x28)
    lui x29, 0x10000
    addi x29, x29, 1536
    sw x29, 16(x28)
    addi x29, x0, 6
    sw x29, 20(x28)
    addi x29, x0, 1
    sw x29, 0(x28)
    lui x28, 0x20000
    addi x28, x28, 1024
stream_acc_1:
    lw x29, 4(x28)
    andi x30, x29, 1
    bne x30, x0, stream_acc_1
    addi x30, x0, 2
    beq x29, x30, stream_acc_1_status
    jal x0, stream_fail
stream_acc_1_status:
    lw x29, 24(x28)
    addi x30, x0, 6
    beq x29, x30, stream_acc_1_progress
    jal x0, stream_fail
stream_acc_1_progress:
    lui x18, 0x10000
    addi x18, x18, 1536
    lw x22, 0(x18)
    lui x18, 0x10000
    addi x18, x18, 516
    lw x10, 0(x18)
    add x22, x22, x10
    lui x18, 0x10001
    addi x18, x18, -1788
    sw x22, 0(x18)
    lui x18, 0x10000
    addi x18, x18, 532
    lw x25, 0(x18)
    .insn r 0x0b, 4, 1, x24, x22, x25 # RQNT8
    lui x18, 0x10001
    addi x18, x18, 257
    sb x24, 0(x18)
    lui x28, 0x20000
    addi x28, x28, 1024
    lui x29, 0x10010
    addi x29, x29, 0
    sw x29, 8(x28)
    lui x29, 0x10000
    addi x29, x29, 432
    sw x29, 12(x28)
    lui x29, 0x10000
    addi x29, x29, 1536
    sw x29, 16(x28)
    addi x29, x0, 6
    sw x29, 20(x28)
    addi x29, x0, 1
    sw x29, 0(x28)
    lui x28, 0x20000
    addi x28, x28, 1024
stream_acc_2:
    lw x29, 4(x28)
    andi x30, x29, 1
    bne x30, x0, stream_acc_2
    addi x30, x0, 2
    beq x29, x30, stream_acc_2_status
    jal x0, stream_fail
stream_acc_2_status:
    lw x29, 24(x28)
    addi x30, x0, 6
    beq x29, x30, stream_acc_2_progress
    jal x0, stream_fail
stream_acc_2_progress:
    lui x18, 0x10000
    addi x18, x18, 1536
    lw x22, 0(x18)
    lui x18, 0x10000
    addi x18, x18, 520
    lw x10, 0(x18)
    add x22, x22, x10
    lui x18, 0x10001
    addi x18, x18, -1784
    sw x22, 0(x18)
    lui x18, 0x10000
    addi x18, x18, 536
    lw x25, 0(x18)
    .insn r 0x0b, 4, 1, x24, x22, x25 # RQNT8
    lui x18, 0x10001
    addi x18, x18, 258
    sb x24, 0(x18)
    lui x28, 0x20000
    addi x28, x28, 1024
    lui x29, 0x10010
    addi x29, x29, 0
    sw x29, 8(x28)
    lui x29, 0x10000
    addi x29, x29, 456
    sw x29, 12(x28)
    lui x29, 0x10000
    addi x29, x29, 1536
    sw x29, 16(x28)
    addi x29, x0, 6
    sw x29, 20(x28)
    addi x29, x0, 1
    sw x29, 0(x28)
    lui x28, 0x20000
    addi x28, x28, 1024
stream_acc_3:
    lw x29, 4(x28)
    andi x30, x29, 1
    bne x30, x0, stream_acc_3
    addi x30, x0, 2
    beq x29, x30, stream_acc_3_status
    jal x0, stream_fail
stream_acc_3_status:
    lw x29, 24(x28)
    addi x30, x0, 6
    beq x29, x30, stream_acc_3_progress
    jal x0, stream_fail
stream_acc_3_progress:
    lui x18, 0x10000
    addi x18, x18, 1536
    lw x22, 0(x18)
    lui x18, 0x10000
    addi x18, x18, 524
    lw x10, 0(x18)
    add x22, x22, x10
    lui x18, 0x10001
    addi x18, x18, -1780
    sw x22, 0(x18)
    lui x18, 0x10000
    addi x18, x18, 540
    lw x25, 0(x18)
    .insn r 0x0b, 4, 1, x24, x22, x25 # RQNT8
    lui x18, 0x10001
    addi x18, x18, 259
    sb x24, 0(x18)
    lui x18, 0x10001
    addi x18, x18, 256
    lb x22, 0(x18)
    addi x24, x0, 0
    addi x20, x0, 1
    addi x23, x0, 4
stream_argmax:
    add x19, x18, x20
    lb x10, 0(x19)
    bge x22, x10, stream_argmax_skip
    addi x22, x10, 0
    addi x24, x20, 0
stream_argmax_skip:
    addi x20, x20, 1
    bne x20, x23, stream_argmax
    lui x19, 0x10001
    addi x19, x19, 272
    sw x24, 0(x19)
report:
    lui x21, 0x20000
    addi x21, x21, 256
    addi x10, x0, 70
    jal x31, send_byte
    addi x10, x0, 86
    jal x31, send_byte
    addi x10, x0, 67
    jal x31, send_byte
    addi x10, x0, 52
    jal x31, send_byte
    lui x18, 0x10000
    addi x18, x18, 1792
    lbu x10, 0(x18)
    jal x31, send_byte
    lui x18, 0x10001
    addi x18, x18, -2048
    addi x20, x0, 96
region_0:
    lbu x10, 0(x18)
    jal x31, send_byte
    addi x18, x18, 1
    addi x20, x20, -1
    bne x20, x0, region_0
    lui x18, 0x10001
    addi x18, x18, 0
    addi x20, x0, 24
region_1:
    lbu x10, 0(x18)
    jal x31, send_byte
    addi x18, x18, 1
    addi x20, x20, -1
    bne x20, x0, region_1
    lui x18, 0x10001
    addi x18, x18, -1792
    addi x20, x0, 16
region_2:
    lbu x10, 0(x18)
    jal x31, send_byte
    addi x18, x18, 1
    addi x20, x20, -1
    bne x20, x0, region_2
    lui x18, 0x10001
    addi x18, x18, 256
    addi x20, x0, 4
region_3:
    lbu x10, 0(x18)
    jal x31, send_byte
    addi x18, x18, 1
    addi x20, x20, -1
    bne x20, x0, region_3
    lui x18, 0x10001
    addi x18, x18, 272
    addi x20, x0, 4
region_4:
    lbu x10, 0(x18)
    jal x31, send_byte
    addi x18, x18, 1
    addi x20, x20, -1
    bne x20, x0, region_4
    addi x10, x0, 69
    jal x31, send_byte
    addi x10, x0, 78
    jal x31, send_byte
    addi x10, x0, 68
    jal x31, send_byte
    addi x10, x0, 33
    jal x31, send_byte
drain:
    lw x11, 4(x21)
    andi x11, x11, 1
    beq x11, x0, drain
    lui x21, 0x20000
    addi x21, x21, 512
    addi x10, x0, 5
    sw x10, 0(x21)
    lui x21, 0x20000
    addi x21, x21, 0
    addi x10, x0, 1
    sw x10, 0(x21)
    ebreak
send_byte:
    lw x11, 4(x21)
    andi x11, x11, 1
    beq x11, x0, send_byte
    sw x10, 0(x21)
    addi x12, x0, 1200
pace:
    addi x12, x12, -1
    bne x12, x0, pace
    jalr x0, 0(x31)
stream_fail:
    lui x21, 0x20000
    addi x21, x21, 512
    addi x10, x0, 15
    sw x10, 0(x21)
    lui x21, 0x20000
    addi x21, x21, 0
    addi x10, x0, 2
    sw x10, 0(x21)
    ebreak
