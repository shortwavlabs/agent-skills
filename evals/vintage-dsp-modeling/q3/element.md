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
