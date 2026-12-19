; F4b: the same loop with a truncating store instead of a rounding one.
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
        MOVE (R2), R5               ; y[n-5]
        MOVE R4, A
        MAC R6, R5                  ; A = x + g y[n-5]
        STA R7
        MOVE R7, (R2)+
        MOVE R7, DAC
        JMP loop
        .drom
coeff:  .dw 24576
