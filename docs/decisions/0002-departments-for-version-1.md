# 0002: Departments for version 1

Date: 2026-12-26
Status: Accepted

## Decision

Version 1 covers six departments, about 200 professors:

- Atmospheric and Oceanic Sciences (AOS)
- Computer Sciences (CS)
- Statistics
- Psychology
- Biochemistry
- Kinesiology

After version 1, the next departments are Biomedical Engineering, then Pediatrics.

## Options considered

- **The original three:** AOS, CS and Statistics
- **Swap Statistics for Psychology**
- **Six departments** (chosen)
- **Add engineering, Pediatrics or Medicine now**

## Why

The app's main feature is linked evidence that a professor has mentored undergrads. The first source of that evidence is the 2025 and 2026 Undergraduate Symposium abstract books, which name mentors.

We compared each department's faculty list with those mentor names:

| Department | Professors listed | Named as a mentor in the books |
| --- | --- | --- |
| Psychology | 36 | 20 |
| Biochemistry | 27 | 14 |
| Kinesiology | 26 | 9 |
| CS | 55 | 5 |
| AOS | 20 | 4 |
| Statistics | 36 | 1 |
| **Total** | **200** | **53** |

These are rough estimates from exact name matches on December 24, 2026. They miss nicknames and may include a wrong person. They are only for choosing departments.

- **More evidence:** the original three gave about 10 of 111 professors. Six departments give about 53 of 200.
- **Little extra code:** CS, Statistics, Psychology, Biochemistry and Kinesiology publish their faculty lists in the same format, so one parser reads all five.
- **More of our users:** Psychology, Biochemistry and Kinesiology suit pre-health students.
- **Statistics stays:** a low count means few names in two books, not that the department turns students away. It offers research credit through STAT 699.

## Downsides we accept

- **More checking by hand:** name matches and search results must be checked in six fields instead of three.
- **Uneven evidence:** most Statistics, CS and AOS professors will show "No public record found." The site must make clear that this doesn't mean they don't take undergrads.
- **No engineering yet:** the engineering directory refuses automated requests, and we don't work around that.
- **No clinical departments yet:** Pediatrics and Medicine would each need their own parser.

If Biochemistry or Kinesiology turns out to need special work, we drop it. If time runs short, Statistics is the first department to go.
