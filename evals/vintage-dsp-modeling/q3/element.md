# The processing element, as the service manual states it

Every statement is taken from one document: Eventide's H3000 Service Manual, a scan of 62 pages with no text layer,
in the private record. The pages were rendered and read on 2026-12-19. A page number follows each statement; it is
the number printed on the page, one less than the page's place in the file. Where the manual is silent, this file says so.

Labels: REPORTED is what the document says. Nothing here was measured on a unit.

## The element

- There are **three processing elements**. "The three PELs (Processing ELements) must operate on the same clock
  cycle. If one, for example runs a bit slower than the others it will corrupt the audio data that is being processed
  by the three. This will most likely result in 'GARBAGE AUDIO'." (page 27, PEL synchronization)
- **Each is a TMS32010.** "Each TMS32010 has a clock input (approximately 18.6 MHz) and a divided by four clock
  output (pin 6). This 4.65 MHz signal is then compared to the main timing CLK4 signal, which is the same frequency,
  by an Exclusive OR gate in U129." (page 27)
- **The comparison is analog, not logical.** "If this were a perfect world the two clock signals being compared
  would be exactly the same and the output of the XOR gate would remain low. Needless to say the 2 signals will most
  likely slide in and out of sync with time, temperature and component tolerances. When this happens a short high
  pulse will be seen at the XOR output." (page 27; the paragraph continues on the next page, not read)
- **The brain is kept in step with the elements.** "BRAIN SYNC is the signal that keeps the BRAIN microprocessor in
  synchronization with the PELs (the TMS32010 processors). All of the processors must stay 'in sync' for the entire
  system to work." (page 27, Pulse generators)
- **One clock reaches every element.** "CLK4 is sent through U129 to power up enough to drive the BRAINCLK signal
  which goes everywhere on the board." (page 27)

## The rates the element works against (page 26, Clock generator, and page 27)

- "CLK1S is the input sample rate which in reality 44.1 kHz."
- "CLK2S is 44.1 KHz divided by 2 or 22.05 KHz."
- "CLK1S and 2S are exact values."
- "40 MHz is only an approximation (it was based on a 48kHz sample rate, which was not used)."
- The manual gives no tolerance for the 18.6 MHz and calls it approximate.

## What the manual does not say, on these pages

- **How many instruction cycles an element has per sample.** It gives the element's clock and the sample rate, and
  not the length of an instruction in cycles. That each instruction takes one period of the divided-by-four clock is
  stated in the TMS32010's own documentation, which is not in the record for this point.
- **What the brain does with BRAIN SYNC**, beyond keeping the processors in step.
- **What the element does when it falls behind**, beyond "garbage audio".
- **How the three elements share work.** Mailboxes and the shared bus are in the manual's table of contents, under
  "Brain interprocessor mailboxes" and "Brain peripherals"; those pages were not located in the scan, whose printed
  page numbers do not match its table of contents.

## The closing phase: the pages that were missing, and what they say

On 2026-12-19, in the closing phase, one bounded search of the same scan located the pages, by rendering and reading
it in order rather than by its table of contents. Everything below is REPORTED from that reading. The paragraphs
above are as first written and are not withdrawn; where the two disagree, the disagreement is recorded.

**Page 30, Processing elements.**

- **Three elements, each a TMS32010**, identical except for a pair of factory-programmed PROMs in each, S288s marked
  `PROMSL1A/1B` and `PROMSL2A/2B`, which fix the element's number.
- **"X2 is the input clock signal. This runs at 18.35 MHz."**
- **A programme is loaded by a reset.** RESET TO PELS is asserted whenever a new instruction or program is loaded into
  an element from the Brain through the application ROMs. The program memory is two 2K by 8 RAMs, U111 and U112. The
  boot ROMs, U113 and U114, hold a short reset routine that loads address and data from the Brain.
- **"SAMPLE CLOCK 44.1 kHz."**

**Page 36, Global control circuitry: mailboxes.**

- **The mailboxes are latches.** Six 74HC374 octal latches, which the text names "U95 through U99", in three pairs:
  the count and the labels do not line up. They are "best thought of as one 16 bit RAM", with their inputs and
  outputs on the global data bus, written on a low clock transition and enabled by their output enable.
- **What they carry.** They are "used to transfer 16 bit data from PEL to PEL and from the Brain to the PELs as
  well as from the PELs to the Brain". They are clocked by U92 and enabled by U91.
- **How they are read.** The read decodes are READ ADC, READ BRAIN DATA, READ BRAIN ADDRESS, which carries the
  Brain's address and the element's select, READ DELAY, READ STATUS, and three READ MAILBOXES lines.

**Page 37, Global control circuitry: writes, and the bulk memory.**

- **How they are written.** WRITE DELAY ADDRESS, WRITE RIGHT DAC, WRITE LEFT DAC, WRITE DELAY, three WRITE MAILBOXES
  lines, PEL FIRQ, an interrupt from the elements to the Brain, RESET FASTHAND, WRITE FLAGS, WRITE FSYN and WRITE
  DELAY PAGE. There is a PEL expansion connector, J14.
- **The delay memory.** A delay of up to 1.5 s from a "64 K word array" of 64K by 4 DRAMs, addressed by a memory
  address register and counter with eight address lines.

### A discrepancy in the manual

Page 27 gives the element's clock as "approximately 18.6 MHz" and its divided-by-four output as 4.65 MHz. Page 30
gives 18.35 MHz, which divided by four is 4.5875 MHz. The two are 1.4% apart, and over a 44.1 kHz sample that is
1.4 cycles in 105. Which is the element's clock is not settled by the pages read. A note on the schematic, the
marking of the crystal, or a measurement on a unit would settle it. The [frozen predictions](predictions.json.txt)
stand on 4.65 MHz, as they were committed; what they become on 4.5875 MHz is worked out by hand in the
[README](README.md), and no model was run on either.

### What the TMS32010's own guide says of an instruction's length

The First-Generation TMS320 User's Guide, SPRU013, was found in the same search [S20]. It states what page 27 of the
service manual assumes:

- **The instruction cycle is 200 ns** for the TMS32010, the TMS320C10, C11, C15, E15, C17 and E17 (page 1-5).
- **Most instructions take one cycle and one word.** "The instruction set summary consists primarily of single-cycle,
  single-word instructions. Only infrequently used branch and I/O instructions are multicycle" (page 4-8).
- **Seventeen of the sixty do not** (Table 4-2, pages 4-9 to 4-13, read from the text layer). The eleven
  branches, B, BANZ, BGEZ, BGZ, BIOZ, BLEZ, BLZ, BNZ, BV, BZ and CALL, take two cycles and two words. CALA, RET, IN
  and OUT take two cycles and one word. TBLR and TBLW take three cycles and one word.
- **The divided-by-four clock is the instruction cycle**, on the guide's own statements. The service manual's clock
  output on pin 6 is the guide's CLKOUT, the "system clock output (one-fourth crystal/CLKIN frequency)" (page
  2-7), and X2 is its "input pin to the internal oscillator from the crystal". "On the falling edge of CLKOUT, the
  program counter is loaded with the address of the instruction to be prefetched while the current instruction is
  decoded and begins execution" (page 3-22): one single-cycle instruction begins in each of its periods.

So the assumption the frozen predictions rest on, that an element performs one instruction in one period of its
divided-by-four clock, holds for forty-three instructions and not for seventeen. A model of an element's time budget
counts each instruction's cycles; the frozen predictions are arithmetic on cycles and are unaffected.

### Still not said, on any page read

- **Which clock**: 18.35 MHz or about 18.6 MHz.
- **How a programme reaches an element**: in what order address and data are loaded, what the element executes while
  they are, and what the reset routine does with the PROM pair.
- **Who may write a mailbox, and when**: the pages name the lines and the direction of each transfer; they do not
  state the handshake between a write and the element's next sample, nor when a value written by the Brain changes an
  element's audio.
- **The elements' sample schedule**: whether each processes every sample, one channel, or every third sample. Page 27
  says they must operate on the same clock cycle; pages 30, 36 and 37 do not divide the work.
- **What the brain does with BRAIN SYNC**, and what an element does when it falls behind: as before.
