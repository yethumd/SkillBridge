# Sample data

Fictional job description and CVs for demos and manual testing. All people, companies, emails and phone numbers are made up (`example.com`, `+94 7x 000 0xxx`).

| File | Format | What it is | Use it to show |
|---|---|---|---|
| `job_description_fullstack.pdf` / `.txt` | PDF, TXT | **Full Stack Engineer (React + Python)** at Lumina Health: 12 must-haves, 5 nice-to-haves (incl. Terraform, which no sample candidate has) | JD upload, requirement extraction |
| `cv_amaya_fernando.pdf` | PDF | **Strong match.** 6 years, React, TypeScript, FastAPI, PostgreSQL, Docker, AWS, GitHub Actions, mentors juniors | "Apply now", recruiter #1 recommendation |
| `cv_ravi_kumar.docx` | DOCX | **Transferable skills.** 4 years, Vue.js, Node.js, MongoDB/MySQL, Kubernetes, GraphQL, Jenkins | Partial matches (Vue.js → React, MySQL → PostgreSQL, Jenkins → GitHub Actions), unique strengths in the graph |
| `cv_dilini_perera.txt` | TXT | **Junior.** Graduate with one year of internship: React, Flask, MySQL, Jest | "Upskill first", the roadmap, the what-if simulator |

`source/` holds the plain-text versions the PDF and DOCX were generated from.

## Results observed (gemma4:26b, December 2026)

AI output can vary slightly between runs. Recruiter ranking on the same files: Amaya #1 (86 overall), Ravi #2 (45), Dilini #3 (26); Terraform is the only requirement nobody covers.

| CV | Match | Must-haves | Readiness |
|---|---|---|---|
| Amaya Fernando | 92% | 96% | Apply now |
| Ravi Kumar | 30% | 29% | Upskill first |
| Dilini Perera | 30% | 33% | Upskill first |

## Demo flows

- **Applicant:** upload `cv_dilini_perera.txt` + `job_description_fullstack.pdf` → gap view → tick skills in the what-if simulator → generate a 3-month roadmap.
- **Recruiter:** upload `job_description_fullstack.pdf` + all three CVs → ranking, recommendation, skill graph (Terraform appears as a requirement nobody covers).
- **Resilience:** restart the backend with `LLM_CHAOS_MODE=down` and run either flow; the app keeps working in fallback mode.
