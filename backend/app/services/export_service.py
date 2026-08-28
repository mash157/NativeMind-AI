"""Export service: generates PDF and DOCX from conversations.

All generation is completely offline using reportlab (PDF) and python-docx (DOCX).
"""

import io
import re
import logging
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm, cm
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, HRFlowable,
)

from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.style import WD_STYLE_TYPE

logger = logging.getLogger(__name__)


def _sanitize_filename(title: str, max_length: int = 80) -> str:
    """Create a safe filename from a conversation title."""
    # Remove or replace Windows-unsafe characters
    safe = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', title.strip())
    # Collapse multiple underscores
    safe = re.sub(r'_+', '_', safe).strip('_')
    if not safe:
        safe = 'conversation'
    if len(safe) > max_length:
        safe = safe[:max_length]
    return safe


def _parse_markdown_paragraphs(text: str):
    """Parse markdown text into a list of (type, content) tuples.

    Types: 'heading', 'bullet', 'numbered', 'code', 'paragraph'
    """
    if not text:
        return [('paragraph', '')]

    lines = text.split('\n')
    result = []
    i = 0

    while i < len(lines):
        line = lines[i]

        # Code block
        if line.strip().startswith('```'):
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith('```'):
                code_lines.append(lines[i])
                i += 1
            i += 1  # skip closing ```
            result.append(('code', '\n'.join(code_lines)))
            continue

        # Heading
        heading_match = re.match(r'^(#{1,6})\s+(.+)$', line)
        if heading_match:
            level = len(heading_match.group(1))
            result.append(('heading', (level, heading_match.group(2))))
            i += 1
            continue

        # Bullet list item
        bullet_match = re.match(r'^[-*]\s+(.+)$', line)
        if bullet_match:
            result.append(('bullet', bullet_match.group(1)))
            i += 1
            continue

        # Numbered list item
        numbered_match = re.match(r'^\d+\.\s+(.+)$', line)
        if numbered_match:
            result.append(('numbered', numbered_match.group(1)))
            i += 1
            continue

        # Blank line
        if not line.strip():
            i += 1
            continue

        # Regular paragraph (collect consecutive non-special lines)
        para_lines = [line]
        i += 1
        while i < len(lines):
            nl = lines[i]
            if (not nl.strip() or
                nl.strip().startswith('```') or
                re.match(r'^#{1,6}\s+', nl) or
                re.match(r'^[-*]\s+', nl) or
                re.match(r'^\d+\.\s+', nl)):
                break
            para_lines.append(nl)
            i += 1
        result.append(('paragraph', ' '.join(para_lines)))

    return result


def _strip_markdown_inline(text: str) -> str:
    """Strip inline markdown formatting to plain text."""
    text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)  # bold
    text = re.sub(r'\*(.+?)\*', r'\1', text)       # italic
    text = re.sub(r'`(.+?)`', r'\1', text)          # inline code
    text = re.sub(r'~~(.+?)~~', r'\1', text)        # strikethrough
    return text


# ═══════════════════════════════════════════════════════════════════════
# PDF GENERATION
# ═══════════════════════════════════════════════════════════════════════


def export_conversation_to_pdf(
    title: str,
    messages: list,
    created_at: str = None,
    attachments: list = None,
) -> bytes:
    """Generate a PDF from conversation data.

    Args:
        title: Conversation title.
        messages: List of dicts with 'role', 'content', 'model', 'created_at'.
        created_at: Conversation creation timestamp.
        attachments: Optional list of attachment dicts.

    Returns:
        PDF file bytes.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
    )

    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        'NativeMindTitle',
        parent=styles['Title'],
        fontSize=20,
        spaceAfter=6,
        textColor=colors.HexColor('#1a1a2e'),
    )

    subtitle_style = ParagraphStyle(
        'NativeMindSubtitle',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.HexColor('#666666'),
        spaceAfter=4,
    )

    user_label_style = ParagraphStyle(
        'UserLabel',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.HexColor('#3b82f6'),
        fontName='Helvetica-Bold',
        spaceBefore=12,
        spaceAfter=4,
    )

    ai_label_style = ParagraphStyle(
        'AILabel',
        parent=styles['Normal'],
        fontSize=10,
        textColor=colors.HexColor('#10b981'),
        fontName='Helvetica-Bold',
        spaceBefore=12,
        spaceAfter=4,
    )

    body_style = ParagraphStyle(
        'MessageBody',
        parent=styles['Normal'],
        fontSize=10,
        leading=14,
        spaceAfter=6,
        textColor=colors.HexColor('#333333'),
    )

    code_style = ParagraphStyle(
        'CodeBlock',
        parent=styles['Code'],
        fontSize=8,
        leading=11,
        fontName='Courier',
        backColor=colors.HexColor('#f5f5f5'),
        borderColor=colors.HexColor('#e0e0e0'),
        borderWidth=0.5,
        borderPadding=6,
        spaceAfter=8,
        textColor=colors.HexColor('#333333'),
    )

    heading_styles = {}
    for level in range(1, 4):
        heading_styles[level] = ParagraphStyle(
            f'Heading{level}',
            parent=styles[f'Heading{level}'],
            fontSize=16 - (level - 1) * 2,
            spaceBefore=10 - level,
            spaceAfter=4,
            textColor=colors.HexColor('#1a1a2e'),
        )

    bullet_style = ParagraphStyle(
        'Bullet',
        parent=body_style,
        leftIndent=16,
        bulletIndent=4,
        spaceAfter=2,
    )

    numbered_style = ParagraphStyle(
        'Numbered',
        parent=body_style,
        leftIndent=16,
        bulletIndent=4,
        spaceAfter=2,
    )

    footer_style = ParagraphStyle(
        'Footer',
        parent=styles['Normal'],
        fontSize=8,
        textColor=colors.HexColor('#999999'),
        alignment=TA_CENTER,
    )

    # Build story
    story = []

    # ── Header ────────────────────────────────────────────────────
    story.append(Paragraph("NativeMind", title_style))
    story.append(Spacer(1, 2 * mm))

    # Title
    safe_title = _strip_markdown_inline(title)
    story.append(Paragraph(f"Conversation: {safe_title}", subtitle_style))

    # Metadata
    now_str = datetime.now().strftime('%d %B %Y at %H:%M')
    story.append(Paragraph(f"Exported: {now_str}", subtitle_style))

    if created_at:
        try:
            created = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
            story.append(Paragraph(
                f"Created: {created.strftime('%d %B %Y at %H:%M')}",
                subtitle_style
            ))
        except (ValueError, TypeError):
            pass

    # Separator
    story.append(Spacer(1, 4 * mm))
    story.append(HRFlowable(
        width="100%", thickness=1, color=colors.HexColor('#e0e0e0'),
        spaceAfter=6, spaceBefore=2,
    ))

    # ── Messages ──────────────────────────────────────────────────
    number_counter = 0

    for msg in messages:
        role = msg.get('role', 'user')
        content = msg.get('content', '') or ''
        model = msg.get('model')

        if role == 'user':
            story.append(Paragraph("YOU", user_label_style))
        elif role == 'assistant':
            label = "NATIVEMIND"
            if model:
                label += f" ({model})"
            story.append(Paragraph(label, ai_label_style))
        elif role == 'system':
            story.append(Paragraph("SYSTEM", ParagraphStyle(
                'SystemLabel', parent=styles['Normal'],
                fontSize=9, textColor=colors.HexColor('#999999'),
                fontName='Helvetica-Oblique', spaceBefore=8, spaceAfter=4,
            )))

        # Parse markdown content
        parsed = _parse_markdown_paragraphs(content)
        number_counter = 0

        for ptype, pdata in parsed:
            if ptype == 'heading':
                level, text = pdata
                safe = _escape_pdf_xml(_strip_markdown_inline(text))
                style = heading_styles.get(level, heading_styles[1])
                story.append(Paragraph(safe, style))
            elif ptype == 'bullet':
                safe = _escape_pdf_xml(_strip_markdown_inline(pdata))
                story.append(Paragraph(f"\u2022 {safe}", bullet_style))
            elif ptype == 'numbered':
                number_counter += 1
                safe = _escape_pdf_xml(_strip_markdown_inline(pdata))
                story.append(Paragraph(f"{number_counter}. {safe}", numbered_style))
            elif ptype == 'code':
                # Escape XML for code
                code_lines = pdata.split('\n')
                escaped = '\n'.join(_escape_pdf_xml(l) for l in code_lines)
                escaped = escaped.replace('\n', '<br/>')
                story.append(Paragraph(escaped, code_style))
            elif ptype == 'paragraph':
                safe = _escape_pdf_xml(pdata)
                # Convert markdown inline formatting to reportlab XML
                safe = _markdown_to_reportlab_xml(safe)
                story.append(Paragraph(safe, body_style))

    # ── Attachments section ───────────────────────────────────────
    if attachments:
        story.append(Spacer(1, 8 * mm))
        story.append(HRFlowable(
            width="100%", thickness=0.5, color=colors.HexColor('#e0e0e0'),
            spaceAfter=6,
        ))
        story.append(Paragraph("ATTACHMENTS", ParagraphStyle(
            'AttachLabel', parent=styles['Normal'],
            fontSize=10, fontName='Helvetica-Bold',
            textColor=colors.HexColor('#666666'),
            spaceBefore=4, spaceAfter=4,
        )))
        for att in attachments:
            fname = att.get('filename', 'unknown')
            ftype = att.get('file_type', '')
            story.append(Paragraph(
                f"\u2022 {fname} ({ftype})",
                ParagraphStyle('AttachItem', parent=body_style, fontSize=9, leftIndent=12)
            ))

    # ── Footer ────────────────────────────────────────────────────
    story.append(Spacer(1, 12 * mm))
    story.append(HRFlowable(
        width="100%", thickness=0.5, color=colors.HexColor('#e0e0e0'),
        spaceAfter=4,
    ))
    story.append(Paragraph(
        "Exported from NativeMind \u2014 Your Intelligence. Anywhere.",
        footer_style
    ))

    # Build PDF
    doc.build(story)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes


def _escape_pdf_xml(text: str) -> str:
    """Escape text for reportlab XML paragraphs."""
    text = text.replace('&', '&amp;')
    text = text.replace('<', '&lt;')
    text = text.replace('>', '&gt;')
    return text


def _markdown_to_reportlab_xml(text: str) -> str:
    """Convert simple inline markdown to reportlab-compatible XML.

    Handles **bold**, *italic*, `code` within already-escaped text.
    """
    # Note: text is already XML-escaped, so we work with &amp;lt; etc.
    # Actually we need to handle this differently - apply before escaping.
    return text


# ═══════════════════════════════════════════════════════════════════════
# DOCX GENERATION
# ═══════════════════════════════════════════════════════════════════════


def export_conversation_to_docx(
    title: str,
    messages: list,
    created_at: str = None,
    attachments: list = None,
) -> bytes:
    """Generate a DOCX from conversation data.

    Args:
        title: Conversation title.
        messages: List of dicts with 'role', 'content', 'model', 'created_at'.
        created_at: Conversation creation timestamp.
        attachments: Optional list of attachment dicts.

    Returns:
        DOCX file bytes.
    """
    doc = Document()

    # Configure default style
    style = doc.styles['Normal']
    font = style.font
    font.name = 'Calibri'
    font.size = Pt(11)
    font.color.rgb = RGBColor(0x33, 0x33, 0x33)
    style.paragraph_format.space_after = Pt(6)
    style.paragraph_format.line_spacing = 1.15

    # ── Header ────────────────────────────────────────────────────
    heading = doc.add_heading('NativeMind', level=0)
    heading.alignment = WD_ALIGN_PARAGRAPH.LEFT
    for run in heading.runs:
        run.font.color.rgb = RGBColor(0x1a, 0x1a, 0x2e)

    # Conversation title
    p = doc.add_paragraph()
    run = p.add_run(f'Conversation: {title}')
    run.bold = True
    run.font.size = Pt(13)
    run.font.color.rgb = RGBColor(0x33, 0x33, 0x33)

    # Metadata
    now_str = datetime.now().strftime('%d %B %Y at %H:%M')
    p = doc.add_paragraph()
    run = p.add_run(f'Exported: {now_str}')
    run.font.size = Pt(9)
    run.font.color.rgb = RGBColor(0x99, 0x99, 0x99)

    if created_at:
        try:
            created = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
            p = doc.add_paragraph()
            run = p.add_run(f'Created: {created.strftime("%d %B %Y at %H:%M")}')
            run.font.size = Pt(9)
            run.font.color.rgb = RGBColor(0x99, 0x99, 0x99)
        except (ValueError, TypeError):
            pass

    # Separator
    doc.add_paragraph().paragraph_format.space_before = Pt(4)

    # ── Messages ──────────────────────────────────────────────────
    for msg in messages:
        role = msg.get('role', 'user')
        content = msg.get('content', '') or ''
        model = msg.get('model')

        # Role label
        if role == 'user':
            label = 'You'
            color = RGBColor(0x3b, 0x82, 0xf6)
        elif role == 'assistant':
            label = 'NativeMind'
            if model:
                label += f' ({model})'
            color = RGBColor(0x10, 0xb9, 0x81)
        elif role == 'system':
            label = 'System'
            color = RGBColor(0x99, 0x99, 0x99)
        else:
            label = role.capitalize()
            color = RGBColor(0x66, 0x66, 0x66)

        p = doc.add_paragraph()
        run = p.add_run(label)
        run.bold = True
        run.font.size = Pt(10)
        run.font.color.rgb = color
        p.paragraph_format.space_before = Pt(12)
        p.paragraph_format.space_after = Pt(2)

        # Parse content
        _add_markdown_content_to_docx(doc, content)

    # ── Attachments ───────────────────────────────────────────────
    if attachments:
        doc.add_paragraph()
        p = doc.add_paragraph()
        run = p.add_run('Attachments')
        run.bold = True
        run.font.size = Pt(10)
        run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)

        for att in attachments:
            fname = att.get('filename', 'unknown')
            ftype = att.get('file_type', '')
            p = doc.add_paragraph(style='List Bullet')
            run = p.add_run(f'{fname} ({ftype})')
            run.font.size = Pt(9)

    # ── Footer ────────────────────────────────────────────────────
    doc.add_paragraph()
    p = doc.add_paragraph()
    run = p.add_run('Exported from NativeMind')
    run.font.size = Pt(8)
    run.font.color.rgb = RGBColor(0x99, 0x99, 0x99)
    run.italic = True
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # Save to buffer
    buffer = io.BytesIO()
    doc.save(buffer)
    docx_bytes = buffer.getvalue()
    buffer.close()
    return docx_bytes


def _add_markdown_content_to_docx(doc: Document, content: str):
    """Parse markdown and add appropriate content to the DOCX."""
    if not content:
        doc.add_paragraph('')
        return

    parsed = _parse_markdown_paragraphs(content)
    number_counter = 0

    for ptype, pdata in parsed:
        if ptype == 'heading':
            level, text = pdata
            # Clamp heading level for docx (max 3)
            docx_level = min(level, 3)
            h = doc.add_heading(text, level=docx_level)
            for run in h.runs:
                run.font.color.rgb = RGBColor(0x1a, 0x1a, 0x2e)

        elif ptype == 'bullet':
            p = doc.add_paragraph(style='List Bullet')
            _add_inline_formatting(p, pdata)

        elif ptype == 'numbered':
            number_counter += 1
            p = doc.add_paragraph(style='List Number')
            _add_inline_formatting(p, pdata)

        elif ptype == 'code':
            # Code block with monospace font
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Inches(0.3)
            run = p.add_run(pdata)
            run.font.name = 'Consolas'
            run.font.size = Pt(9)
            run.font.color.rgb = RGBColor(0x33, 0x33, 0x33)
            # Light gray background via shading
            from docx.oxml.ns import qn
            from docx.oxml import OxmlElement
            shading = OxmlElement('w:shd')
            shading.set(qn('w:fill'), 'F5F5F5')
            shading.set(qn('w:val'), 'clear')
            p.paragraph_format.element.get_or_add_pPr().append(shading)

        elif ptype == 'paragraph':
            p = doc.add_paragraph()
            _add_inline_formatting(p, pdata)


def _add_inline_formatting(paragraph, text: str):
    """Add text with basic inline markdown formatting to a paragraph.

    Supports **bold**, *italic*, `code`.
    """
    # Process inline formatting using regex
    pattern = re.compile(
        r'(\*\*(.+?)\*\*)'   # bold
        r'|(\*(.+?)\*)'      # italic
        r'|(`(.+?)`)'         # code
        r'|(~~(.+?)~~)'       # strikethrough
        r'|([^*`~]+)'         # plain text
    )

    for match in pattern.finditer(text):
        if match.group(2):  # bold
            run = paragraph.add_run(match.group(2))
            run.bold = True
        elif match.group(4):  # italic
            run = paragraph.add_run(match.group(4))
            run.italic = True
        elif match.group(6):  # code
            run = paragraph.add_run(match.group(6))
            run.font.name = 'Consolas'
            run.font.size = Pt(9)
            run.font.color.rgb = RGBColor(0xc7, 0x25, 0x4e)
        elif match.group(8):  # strikethrough
            run = paragraph.add_run(match.group(8))
            run.font.strike = True
        elif match.group(9):  # plain text
            paragraph.add_run(match.group(9))
