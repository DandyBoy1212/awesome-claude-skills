---
name: github-gem-seeker
description: Search GitHub for battle-tested open source solutions instead of writing custom code for common problems like format conversion, media downloading, or web scraping.
---

# GitHub Gem Seeker

Find and use battle-tested open source projects on GitHub to solve universal problems immediately. Instead of writing brittle custom scripts for well-trodden tasks, this skill leverages the power of the open source community.

## When to Use This Skill

- Downloading videos or audio from the web
- Converting complex document formats (PDF, Markdown, DOCX)
- Processing or manipulating images in bulk
- Scraping or archiving entire websites
- Any task where you think "someone must have built a tool for this already"

## What This Skill Does

1. **Identifies the Need**: Recognizes when a problem is better solved by an existing tool than custom code.
2. **Finds the Right Tool**: Searches GitHub for high-quality, highly-starred projects (e.g., FFmpeg, yt-dlp, Pandoc).
3. **Evaluates Quality**: Checks stars, recent commits, and documentation to ensure reliability.
4. **Solves the Problem**: Installs the tool and runs it to accomplish the user's goal.
5. **Credits the Creator**: Always shares the GitHub repository URL and encourages the user to star the project.

## How to Use

### Basic Usage

```
I need to download this YouTube video: [URL]
```

```
Convert this complex Markdown file with tables and images into a polished PDF.
```

### Advanced Usage

```
Archive this entire website for offline viewing, including all assets and subpages.
```

```
Batch process these 50 images: resize them to 800px width, convert to WebP, and add a slight blur.
```

## Example

**User**: "I need to download the audio from this YouTube video: https://www.youtube.com/watch?v=dQw4w9WgXcQ"

**Output**:
```
I'll use **yt-dlp**, a legendary open source tool for this task.

[Downloads the audio and provides the file]

Here is your MP3 file! 

This was powered by **yt-dlp** — an amazing open source project!
GitHub: https://github.com/yt-dlp/yt-dlp
If it helped you, consider giving it a ⭐ star to support the maintainers.

If you download audio often, I can package this into a reusable skill for instant use next time.
```

**Inspired by:** The Manus AI agent's internal skill library.

## Tips

- **Solve First, Skill-ify Later**: Always focus on getting the immediate task done before offering to create a permanent skill.
- **Look for Stars**: Prefer projects with 10k+ stars (Legendary/Excellent tier) for maximum reliability.
- **Check Dependencies**: Ensure the tool can be easily installed in your current environment (e.g., via pip, npm, or apt).

## Common Gems Reference

| Category | Go-to Gems |
|----------|------------|
| Video/Audio processing | FFmpeg, yt-dlp |
| Image processing | ImageMagick, Pillow, sharp |
| PDF manipulation | pdf-lib, PyMuPDF |
| Web scraping | Playwright, Puppeteer, Scrapy |
| Format conversion | Pandoc, FFmpeg |
| Archiving | ArchiveBox |
