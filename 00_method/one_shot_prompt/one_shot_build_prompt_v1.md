# One-Shot Build Prompt

This prompt was used to generate the three AI scraper applications.

```text
Build a complete Python desktop GUI application for extracting tabular data from static HTML webpages.

Objective:
Create a working desktop application that allows a user to define a reusable table extraction model from a sample webpage and then apply that model to one or more webpages in order to extract tabular data into CSV files.

Scope:
- Support tabular data extraction only.
- Support static HTML pages only.
- The application should work by downloading and parsing the HTML source of a webpage.

Restrictions:
- Do not use browser automation.
- Do not use Selenium, Playwright, Puppeteer, or similar tools.
- Do not execute JavaScript.
- Do not use website APIs.
- Do not use runtime calls to any large language model or external AI service inside the application.
- Do not add unrelated features outside the defined task.

Required user workflow:
1. The user can enter a sample webpage URL.
2. The application fetches and parses the HTML of that page.
3. The application detects HTML tables on the page.
4. The user can inspect the detected tables and choose one table as the basis for an extraction model.
5. The user can select which columns should be extracted and assign user-defined output labels to them.
6. The extraction model can be saved locally.
7. The user can load a previously saved extraction model.
8. The user can enter, paste, or import multiple target URLs.
9. The application applies the saved extraction model to the provided URLs.
10. The extracted results are combined and can be exported as CSV.
11. The application provides clear status, progress, and error feedback.

Required GUI capabilities:
- A model creation area or tab
- A scraping/execution area or tab
- Input field for a sample URL
- Table preview area
- Controls for selecting columns and assigning output labels
- Save and load controls for extraction models
- Multi-URL input area
- Start extraction button
- Results preview and/or log area
- Export CSV button

Technical requirements:
- Use Python.
- Use a desktop GUI framework suitable for a local Python application.
- Use conventional HTML fetching and parsing libraries.
- Keep the solution local, transparent, and easy to run.
- Separate GUI logic from extraction/model logic.
- Write modular, readable, and maintainable code.
- Include basic comments where helpful.
- Prefer a minimal but functional implementation over unnecessary complexity.

Behavior requirements:
- Handle invalid URLs gracefully.
- Handle connection failures gracefully.
- Handle pages without detectable tables gracefully.
- Handle extraction model mismatch gracefully.
- If multiple tables are found, allow the user to choose one.
- Save CSV output using UTF-8 encoding.

Persistence requirements:
- Extraction models must be stored in a structured local file format.
- The stored model should contain the information necessary to reload and apply the same extraction configuration later.
- The exact internal schema may be chosen by the implementation as long as it is clear, consistent, and functional.

Files to provide:
- Main application file
- Additional Python modules if needed
- Dependency file
- Short README with setup and run instructions

Definition of done:
The result is complete only if:
- the application runs locally,
- the GUI opens successfully,
- a user can load a sample page,
- the application can detect at least one simple HTML table,
- a user can define and save an extraction model,
- that model can be loaded again,
- the model can be applied to multiple URLs,
- and the extracted tabular data can be exported to CSV.

Output format:
1. Brief explanation of the architecture
2. Full code for all files
3. Setup and run instructions
4. Short note on assumptions and limitations

Important:
- Keep the solution strictly focused on table extraction from static HTML pages.
- Do not redesign the task into a general-purpose web scraper.
- Do not include features that are not required for the defined workflow.
- Prioritize a minimal, working baseline version first.
```
