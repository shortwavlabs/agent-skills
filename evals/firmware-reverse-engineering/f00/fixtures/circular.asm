; F3: a delay line of eight words with two circular pointers: y = (x + x[n-4]) / 2.
        .org 0x0004
start:  MOVE #0x0200, B0
        MOVE #8, M0
        MOVE #0x0200, B1
        MOVE #8, M1
        MOVE #0x0200, R0
        MOVE #0x0204, R1            ; four samples behind R0
        MOVE #coeff, R3
        MOVE (R3), R6               ; 0.5
loop:   MOVE FRAME, R4
        AND #1, R4
        BEQ loop
        MOVE ADC, R4
        MOVE R4, (R0)+              ; buffer[p] = x
        MOVE (R1)+, R5              ; buffer[p - 4]
        MPY R6, R4                  ; A = x
        MAC R6, R5                  ; A += x[n-4]
        STR DAC                     ; half of the sum
        JMP loop
        .drom
coeff:  .dw 16384
