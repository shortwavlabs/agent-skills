; F1: fixed-point gain. y = round(g x) with g = 0.6 in Q15. No state, one coefficient from data ROM.
        .org 0x0004
start:  MOVE #coeff, R1             ; address of the coefficient, in data ROM
        MOVE (R1), R6               ; R6 = g
loop:   MOVE FRAME, R4
        AND #1, R4
        BEQ loop                    ; wait for a frame
        MOVE ADC, R4                ; x
        MPY R4, R6                  ; A = 2 g x
        STR DAC                     ; y = round(A / 2^16)
        JMP loop
        .drom
coeff:  .dw 19661                   ; 0.6
