; B5: a control task writes the status register from the mailbox, every sixteenth frame: only the overflow flag,
;     from bit 4 of parameter 0. While it is set the output is -x, otherwise x.
        .org 0x0004
start:  MOVE #15, R7                ; the control task runs when this counter wraps
        MOVE #0, PARAMSEL           ; parameter 0
loop:   MOVE FRAME, R4
        AND #1, R4
        BEQ loop
        ADD #1, R7
        AND #15, R7
        BNE audio                   ; every sixteenth frame: the control task
        MOVE PFLAG, R5
        AND #1, R5
        BEQ audio
        MOVE PARAM, R5
        AND #16, R5                 ; only V is written; a MOVE, an AND and this ADD leave it alone
        MOVE R5, SR
audio:  MOVE ADC, R4                ; a MOVE changes Z and N, not V
        BVS invert
        JMP plain
invert: NEG R4
plain:  MOVE R4, DAC
        JMP loop
