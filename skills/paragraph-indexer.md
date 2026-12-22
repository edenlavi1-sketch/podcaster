# Skill: Paragraph Indexer

## Purpose
Prepare raw book chapter text so that every paragraph is explicitly numbered and chunked into manageable blocks before sending to an LLM for teacher-style read-along scripting.

## Input
- Raw text extracted from a book chapter (PDF, EPUB, or copied text), cleaned of obvious running headers/page numbers.

## Rules
1. Split text into clean paragraphs separated by blank lines.
2. Assign sequential tags `[P1]`, `[P2]`, `[P3]`, ... in strict reading order.
3. Do NOT rewrite, summarize, or drop paragraphs during indexing.
4. Group paragraphs into chunks of **6 to 10 paragraphs** per batch so the script generator does not rush or skip blocks.

## Output Format
For each batch:
- Header: `Batch X (Paragraphs [Pi] to [Pj])`
- Body: Each paragraph prefixed on its own tag line or inline marker (`[P#] ...`) ready to paste into the **Teacher Read-Along Scripter** skill.