; Q1: emulator qualification. Passes x through while executing every instruction at least once per frame. A wrong
; flag, address update or arithmetic rule takes the programme to `bad`, which outputs zero instead.
        .org 0x0004
start:  MOVE #half, R3
        MOVE (R3), R3               ; 0.5
        MOVE #0x0700, B0
        MOVE #4, M0
        MOVE #0x0700, R0
        MOVE #0x0704, R1
        MOVE #0x0710, R2
loop:   MOVE FRAME, R4
        AND #1, R4
        BEQ loop
        MOVE ADC, R4                ; x, never zero in the stimulus
        JSR sub                     ; comes back unchanged
        CMP #0, R4
        BEQ bad
        MOVE R4, (R0)+              ; buffer[p] = x; R0 steps through a circular buffer of four
        ADD #0, (R0)                ; read-modify-write without an update
        SUB #0, (R1)+               ; read-modify-write with a post-increment, linear
        CLR
        MACP R1, R2                 ; A += 2 * zero * zero; both registers advance
        CMP #0, A
        BNE bad
        MPY R4, R3                  ; A = x / 2
        MAC R4, R3                  ; A = x
        STR R5                      ; round: x
        CMP R4, R5
        BNE bad
        ADD R4, A                   ; A = 2x
        SUB R4, A                   ; A = x
        STA R6                      ; x
        CMP R4, R6
        BNE bad
        MOVE R4, R5
        AND #0x3FFF, R5             ; x without its top two bits
        MOVE R5, R6
        ASL R6                      ; doubled; a negative value would carry, this one cannot
        BCS bad
        LSR R6                      ; back
        CMP R5, R6
        BNE bad
        NEG R6                      ; -x
        CMP R4, R6
        BEQ bad
        MOVE #5, R6
        CMP #7, R6                  ; 5 against 7: below, unsigned below, not equal
        BGE bad
        BCC bad
        BEQ bad
        BLT ok1
        JMP bad
ok1:    BCS ok2
        JMP bad
ok2:    MOVE #0x7FFF, R6
        ADD #1, R6                  ; 0x8000: signed overflow, negative, no carry
        BVC bad
        BCS bad
        BLT ok3
        JMP bad
ok3:    MOVE SR, R7
        AND #30, R7                 ; keeps the flags, clears SA
        MOVE R7, SR
        BVS ok4
        JMP bad
ok4:    AND #14, R7                 ; clears V
        MOVE R7, SR
        BVS bad
        BVC ok5
        JMP bad
ok5:    MOVE #0x7FFF, R6
        MOVE R6, A
        ADD R6, A
        ADD R6, A                   ; three times full scale
        SAT                         ; limited to full scale; V set
        STA R6
        CMP #0x7FFF, R6
        BNE bad
        MOVE SR, R7
        AND #14, R7
        MOVE R7, SR
        BVS bad
        MOVE R4, A
        RND                         ; A stays x: its low 16 bits are zero
        STR R6
        STA R7
        CMP R4, R6
        BNE bad
        CMP R4, R7
        BNE bad
        CLR
        CMP #0, A
        BNE bad
        MOVE R4, R6
        AND #0xFFFF, R6
        CMP R4, R6
        BNE bad
        OR #0x0000, R6
        CMP R4, R6
        BNE bad
        MOVE R6, X
        MOVE X, Y
        MOVE Y, DAC
        JMP loop
bad:    MOVE #0, R4
        MOVE R4, DAC
        JMP loop
sub:    NEG R4
        NEG R4
        RTS
        .drom
half:   .dw 16384
