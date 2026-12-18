; F6: a coefficient that follows the mailbox through a one-pole smoother, c += (t - c) / 16. The mailbox is read
; every sixteenth frame; the output is c x.
        .org 0x0004
start:  MOVE #0x0600, R2            ; c
        MOVE #0x0601, R3            ; t
        MOVE #one, R0
        MOVE (R0), R1               ; 1/16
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
        MOVE R5, (R3)               ; t = mailbox
audio:  MOVE (R3), R5
        MOVE (R2), R6               ; c
        SUB R6, R5                  ; d = t - c
        MPY R1, R5                  ; A = 2 d / 16
        ADD R6, A                   ; A += c << 16
        STA (R2)                    ; c = trunc(c + d / 16)
        MOVE ADC, R4
        MPY (R2), R4                ; A = 2 c x
        STR DAC
        JMP loop
        .drom
one:    .dw 2048
