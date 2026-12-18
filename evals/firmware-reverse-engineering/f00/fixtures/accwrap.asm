; B1: 300 products of -1 by -1 in every frame. The accumulator passes 2^39 and wraps while SA is 0. The input is
;     never read; the output is the same word every frame.
        .org 0x0004
start:  MOVE #coeffs, R0             ; the data-ROM word, read through R0 and never incremented
loop:   MOVE FRAME, R4
        AND #1, R4
        BEQ loop
        MOVE #0x012C, R7             ; 300
        CLR
again:  MAC (R0), (R0)               ; A = A + 2 (-1) (-1), which is 1.0: 2^31 in the accumulator
        SUB #1, R7
        BNE again
        STR DAC
        JMP loop
        .drom
coeffs: .dw 0x8000                  ; -1
