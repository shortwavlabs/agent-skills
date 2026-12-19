; B3: five status bits of 16-bit operations on the input, each moved to its own place in the output through SR.
;     bit 0: V of x + x      bit 1: C of x + x      bit 2: C of 0 - x      bit 3: N of 0 - x      bit 4: Z of x against 100
;     SR is written with 0 at the start of every frame: V stays set until SR is written, and this flag is to be
;     that of this frame's ADD alone.
        .org 0x0004
start:  MOVE FRAME, R4
        AND #1, R4
        BEQ start
        MOVE #0, SR                 ; every flag clear, V included
        MOVE ADC, R4                ; x
        MOVE #0, R5                 ; the output, one flag at a time
        MOVE R4, R6
        ADD R4, R6                  ; x + x: V in bit 4, C in bit 1
        MOVE SR, X                  ; the flags of the sum, kept in the scratch register X
        MOVE X, R7
        AND #16, R7
        LSR R7
        LSR R7
        LSR R7
        LSR R7                      ; V, down to bit 0
        OR R7, R5                   ; bit 0
        MOVE X, R7
        AND #2, R7                  ; C, already at bit 1
        OR R7, R5                   ; bit 1
        MOVE #0, R6
        SUB R4, R6                  ; 0 - x: C in bit 1, N in bit 3
        MOVE SR, X
        MOVE X, R7
        AND #2, R7
        ASL R7                      ; C, up to bit 2
        OR R7, R5                   ; bit 2
        MOVE X, R7
        AND #8, R7                  ; N, already at bit 3
        OR R7, R5                   ; bit 3
        CMP #0x0064, R4             ; Z in bit 2
        MOVE SR, R7
        AND #4, R7
        ASL R7
        ASL R7                      ; Z, up to bit 4
        OR R7, R5                   ; bit 4
        MOVE R5, DAC
        JMP start
