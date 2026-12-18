; F4c: a feed-forward echo, y = x + g x[n-5]: the input is delayed, nothing recirculates.
        .org 0x0004
start:  MOVE #0x0300, B2
        MOVE #5, M2
        MOVE #0x0300, R2
        MOVE #coeff, R3
        MOVE (R3), R6               ; g
loop:   MOVE FRAME, R4
        AND #1, R4
        BEQ loop
        MOVE ADC, R4
        MOVE (R2), R5               ; x[n-5]
        MOVE R4, A
        MAC R6, R5                  ; A = x + g x[n-5]
        STR R7
        MOVE R4, (R2)+
        MOVE R7, DAC
        JMP loop
        .drom
coeff:  .dw 24576
