; B4: a branch on V. The output is x + x while that fits in 16 bits, and x once it has not: V stays set until SR
;     is written, and nothing here writes it. The only state is that flag.
        .org 0x0004
start:  MOVE FRAME, R4
        AND #1, R4
        BEQ start
        MOVE ADC, R4                ; x
        MOVE R4, R6
        ADD R4, R6                  ; x + x, or a signed overflow
        BVS keep                    ; V set: the sum does not fit
        MOVE R6, R4
keep:   MOVE R4, DAC
        JMP start
