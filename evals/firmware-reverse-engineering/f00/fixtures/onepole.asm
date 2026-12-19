; F2: one-pole low-pass, y += a (x - y), a = 0.3 in Q15. The state is stored truncated.
        .org 0x0004
start:  MOVE #coeff, R1
        MOVE (R1), R6               ; a
        MOVE #0x0100, R2            ; address of the state
loop:   MOVE FRAME, R4
        AND #1, R4
        BEQ loop
        MOVE ADC, R4                ; x
        MOVE (R2), R5               ; y
        MOVE R4, R7
        SUB R5, R7                  ; d = x - y, 16 bits
        MOVE R5, A                  ; A = y << 16
        MAC R6, R7                  ; A += 2 a d
        STA (R2)                    ; y = trunc(A / 2^16)
        MOVE (R2), R7
        MOVE R7, DAC
        JMP loop
        .drom
coeff:  .dw 9830                    ; 0.3
