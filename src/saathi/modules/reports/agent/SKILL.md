---
name: weekly-report
description: How to write the words of the weekly report and make its PDF from figures.json and brand.json with the template.
---
1. Read figures.json in full. Do not open brand.json.
2. Write words.json, with these keys:
   - "headline": one sentence, at most 110 characters, with what matters most this week.
   - "summary": two or three sentences, at most 320 characters. Do not repeat the headline.
   - "needs": a list of at most three things the owner should do, most urgent first. Each is {"what": "Hall one: call the vendor", "why": "one short sentence"}. A vendor who has not answered, something nobody was told of, and cover that ends soon belong here. A visit that is already booked does not. "what" is something the owner can do now; never "find out" what the file does not say. Nothing to do: an empty list.
   Give the date something ends, not "days from today": the report is read later.
   Write every count in digits (3, not three), and money as Rs 3,350.
3. Run, with the template that lies beside this file:
   python3 make_report.py figures.json brand.json words.json weekly-report.pdf
   If it says that something is wrong with the words, correct words.json and run it again. Never change the template or the figures.
4. Look at the PDF once: no text cut off, nothing overlapping.
5. Share weekly-report.pdf. Then answer with the headline only.
