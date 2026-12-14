"""Render the multilingual weather report PDFs with Chromium."""

from __future__ import annotations

import html
import os
from collections.abc import Iterable
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from .config import PROJECT_ROOT
from .corpus import (
    LANGUAGES,
    MonthlyNormal,
    WeatherDataset,
    annual_summary,
    best_months,
    format_number,
)
from .i18n import DIRECTIONS, month_name, report_strings, weather_label

TEMPLATE_DIR = PROJECT_ROOT / "templates"


class PDFRenderError(RuntimeError):
    """Raised when the report template or Chromium rendering fails."""


def best_month_names(normals: Iterable[MonthlyNormal], language: str) -> str:
    return ", ".join(month_name(month, language) for month in best_months(normals))


def _environment(template_dir: Path) -> Environment:
    env = Environment(
        loader=FileSystemLoader(str(template_dir)),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.globals.update(
        weather_label=weather_label,
        month_name=month_name,
        format_number=format_number,
        annual_summary=annual_summary,
        best_month_names=best_month_names,
    )
    return env


def render_html(dataset: WeatherDataset, language: str, template_dir: Path | None = None) -> str:
    if language not in LANGUAGES:
        raise PDFRenderError(f"Unsupported language: {language}")
    directory = Path(template_dir) if template_dir else TEMPLATE_DIR
    env = _environment(directory)
    try:
        template = env.get_template("corpus.html.j2")
        css = (directory / "style.css").read_text(encoding="utf-8")
        return template.render(
            dataset=dataset,
            lang=language,
            direction=DIRECTIONS[language],
            t=report_strings(language),
            css=css,
        )
    except Exception as exc:  # Jinja raises several template/loader error types.
        raise PDFRenderError(f"Could not render {language} HTML template: {exc}") from exc


def _footer_template(dataset: WeatherDataset, language: str) -> str:
    direction = DIRECTIONS[language]
    page_word = html.escape(str(report_strings(language)["page_label"]))
    meta = html.escape(f"{dataset.generated_at_local} · Open-Meteo")
    return (
        f'<div dir="{direction}" style="width:100%; font-family: Segoe UI, Tahoma, Arial, sans-serif; '
        'font-size:7pt; color:#5f6f73; text-align:center; padding:0 12mm;">'
        f'{meta} · {page_word} <span class="pageNumber"></span>/<span class="totalPages"></span>'
        "</div>"
    )


def render_pdfs(
    dataset: WeatherDataset,
    output_dir: Path | str,
    *,
    languages: Iterable[str] = LANGUAGES,
    template_dir: Path | None = None,
) -> dict[str, Path]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    selected = tuple(languages)

    try:
        from playwright.sync_api import Error as PlaywrightError
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise PDFRenderError(
            "Playwright is not installed. Run `pip install -r requirements.txt` and `playwright install chromium`."
        ) from exc

    results: dict[str, Path] = {}
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page()
            page.emulate_media(media="print")
            try:
                for language in selected:
                    document = render_html(dataset, language, template_dir)
                    target = output / f"tunisia_weather_{language}.pdf"
                    temporary = target.with_suffix(".pdf.tmp")
                    page.set_content(document, wait_until="load")
                    page.pdf(
                        path=str(temporary),
                        format="A4",
                        print_background=True,
                        display_header_footer=True,
                        header_template="<div></div>",
                        footer_template=_footer_template(dataset, language),
                        margin={"top": "14mm", "bottom": "18mm", "left": "14mm", "right": "14mm"},
                    )
                    os.replace(temporary, target)
                    results[language] = target
            finally:
                browser.close()
    except PDFRenderError:
        raise
    except PlaywrightError as exc:
        raise PDFRenderError(
            "Chromium could not render the PDFs. Run `playwright install chromium` and try again. "
            f"Details: {exc}"
        ) from exc

    return results


def render_pdf(
    dataset: WeatherDataset,
    language: str,
    output_path: Path | str,
    *,
    template_dir: Path | None = None,
) -> Path:
    output = Path(output_path)
    rendered = render_pdfs(
        dataset,
        output.parent,
        languages=(language,),
        template_dir=template_dir,
    )
    produced = rendered[language]
    if produced != output:
        os.replace(produced, output)
    return output


def render_all_pdfs(
    dataset: WeatherDataset,
    output_dir: Path | str,
    *,
    template_dir: Path | None = None,
) -> dict[str, Path]:
    return render_pdfs(dataset, output_dir, languages=LANGUAGES, template_dir=template_dir)
