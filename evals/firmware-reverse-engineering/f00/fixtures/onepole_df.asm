; F2b: the same filter in direct form, y = trunc(a x + b y): two coefficients, one rounding point.
        .org 0x0004
start:  MOVE #coeff, R1
        MOVE (R1)+, R6              ; a
        MOVE (R1)+, R7              ; b
        MOVE #0x0100, R2
loop:   MOVE FRAME, R4
        AND #1, R4
        BEQ loop
        MOVE ADC, R4
        MOVE (R2), R5               ; y
        MPY R6, R4                  ; A = 2 a x
        MAC R7, R5                  ; A += 2 b y
        STA (R2)
        MOVE (R2), R5
        MOVE R5, DAC
        JMP loop
        .drom
coeff:  .dw 9830, 22938             ; 0.3 and 0.7
