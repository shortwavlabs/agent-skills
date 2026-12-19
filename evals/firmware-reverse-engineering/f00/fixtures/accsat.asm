; B2: the same 300 products with saturation selected at the start: the accumulator is limited at the first and
;     never leaves 1 - 2^-15. The input is never read; the output is the same word every frame.
        .org 0x0004
start:  MOVE #coeffs, R0             ; the data-ROM word, read through R0 and never incremented
        MOVE #1, SR                  ; SA = 1 for the rest of the run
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
