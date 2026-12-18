; F5: a four-tap moving sum through two circular buffers (MACP). Parameter 0 in the mailbox selects saturation.
        .org 0x0004
start:  MOVE #coeffs, R1
        MOVE #0x0400, R3
        MOVE (R1)+, R5
        MOVE R5, (R3)+
        MOVE (R1)+, R5
        MOVE R5, (R3)+
        MOVE (R1)+, R5
        MOVE R5, (R3)+
        MOVE (R1)+, R5
        MOVE R5, (R3)+
        MOVE #0x0400, B0            ; coefficients: a circular buffer of four, read by R0
        MOVE #4, M0
        MOVE #0x0500, B1            ; input: a circular buffer of four, read by R1
        MOVE #4, M1
        MOVE #0x0400, R0
        MOVE #0x0500, R1
        MOVE #7, R7                 ; the control task runs when this counter wraps
        MOVE #0, PARAMSEL           ; parameter 0
loop:   MOVE FRAME, R4
        AND #1, R4
        BEQ loop
        ADD #1, R7
        AND #7, R7
        BNE audio                   ; every eighth frame: the control task
        MOVE PFLAG, R5
        AND #1, R5
        BEQ audio
        MOVE PARAM, R5
        AND #1, R5
        BEQ saoff
        MOVE SR, R5
        OR #1, R5
        MOVE R5, SR
        JMP audio
saoff:  MOVE SR, R5
        AND #30, R5
        MOVE R5, SR
audio:  MOVE ADC, R4
        MOVE (R1)-, R5              ; step back over the oldest sample
        MOVE R4, (R1)               ; the new sample takes its place
        CLR
        MACP R0, R1
        MACP R0, R1
        MACP R0, R1
        MACP R0, R1
        STR DAC
        JMP loop
        .drom
coeffs: .dw 29491, 29491, 29491, 29491   ; 0.9 each
