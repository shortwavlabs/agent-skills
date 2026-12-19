; F7: the same control-rate read without smoothing: the coefficient steps to the mailbox value.
        .org 0x0004
start:  MOVE #0x0600, R2            ; c
        MOVE #15, R7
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
        MOVE R5, (R2)               ; c = mailbox
audio:  MOVE ADC, R4
        MPY (R2), R4                ; A = 2 c x
        STR DAC
        JMP loop
