#!/usr/bin/env python3
"""
Generate a professional Word (.docx) project report for
'Ali Baba and the Polyglotta — Opensesame' project.
"""

from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor, Emu
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.section import WD_ORIENT
from docx.oxml.ns import qn, nsdecls
from docx.oxml import parse_xml
import os

# ────────────────────────── helpers ──────────────────────────

def set_cell_shading(cell, color_hex):
    """Set background color of a table cell."""
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{color_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)

def set_cell_text(cell, text, bold=False, size=10, alignment=WD_ALIGN_PARAGRAPH.LEFT, color=None, font_name='Calibri'):
    """Set text in a cell with formatting."""
    cell.text = ''
    p = cell.paragraphs[0]
    p.alignment = alignment
    run = p.add_run(text)
    run.font.size = Pt(size)
    run.bold = bold
    run.font.name = font_name
    if color:
        run.font.color.rgb = color

def add_table_row(table, cells_data, header=False):
    """Add a row to table. cells_data is list of strings."""
    row = table.add_row()
    for i, text in enumerate(cells_data):
        cell = row.cells[i]
        set_cell_text(cell, text, bold=header, size=10 if not header else 10)
        if header:
            set_cell_shading(cell, "1F3864")
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    return row

def create_styled_table(doc, headers, rows, col_widths=None):
    """Create a professionally styled table."""
    table = doc.add_table(rows=0, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = 'Table Grid'

    # Header row
    add_table_row(table, headers, header=True)

    # Data rows
    for i, row_data in enumerate(rows):
        r = add_table_row(table, row_data)
        if i % 2 == 1:
            for cell in r.cells:
                set_cell_shading(cell, "F2F2F2")

    # Set column widths if provided
    if col_widths:
        for row in table.rows:
            for i, width in enumerate(col_widths):
                row.cells[i].width = Inches(width)

    return table

def add_image_placeholder(doc, caption="[Insert image here]", width_inches=5.5):
    """Add a visible image placeholder box with caption."""
    # Create a bordered paragraph that looks like a placeholder
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)

    # Add border to paragraph
    pPr = p._p.get_or_add_pPr()
    pBdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}>'
        '  <w:top w:val="single" w:sz="4" w:space="8" w:color="AAAAAA"/>'
        '  <w:left w:val="single" w:sz="4" w:space="8" w:color="AAAAAA"/>'
        '  <w:bottom w:val="single" w:sz="4" w:space="8" w:color="AAAAAA"/>'
        '  <w:right w:val="single" w:sz="4" w:space="8" w:color="AAAAAA"/>'
        '</w:pBdr>'
    )
    pPr.append(pBdr)

    run = p.add_run(f"\n\n\n{caption}\n\n\n")
    run.font.size = Pt(11)
    run.font.color.rgb = RGBColor(0x99, 0x99, 0x99)
    run.font.italic = True
    run.font.name = 'Calibri'

    return p

def add_figure_caption(doc, number, text):
    """Add a figure caption below an image placeholder."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(12)
    run = p.add_run(f"Figure {number}: ")
    run.bold = True
    run.font.size = Pt(9)
    run.font.name = 'Calibri'
    run = p.add_run(text)
    run.font.size = Pt(9)
    run.font.name = 'Calibri'
    run.font.italic = True

def set_normal_style(doc):
    """Configure the Normal style for the entire document."""
    style = doc.styles['Normal']
    style.font.name = 'Calibri'
    style.font.size = Pt(11)
    style.paragraph_format.space_after = Pt(6)
    style.paragraph_format.line_spacing = 1.15

def configure_heading_styles(doc):
    """Configure heading styles."""
    # Heading 1
    h1 = doc.styles['Heading 1']
    h1.font.name = 'Calibri'
    h1.font.size = Pt(18)
    h1.font.color.rgb = RGBColor(0x1F, 0x38, 0x64)
    h1.font.bold = True
    h1.paragraph_format.space_before = Pt(24)
    h1.paragraph_format.space_after = Pt(12)
    h1.paragraph_format.page_break_before = True

    # Heading 2
    h2 = doc.styles['Heading 2']
    h2.font.name = 'Calibri'
    h2.font.size = Pt(14)
    h2.font.color.rgb = RGBColor(0x1F, 0x38, 0x64)
    h2.font.bold = True
    h2.paragraph_format.space_before = Pt(18)
    h2.paragraph_format.space_after = Pt(8)
    h2.paragraph_format.page_break_before = False

    # Heading 3
    h3 = doc.styles['Heading 3']
    h3.font.name = 'Calibri'
    h3.font.size = Pt(12)
    h3.font.color.rgb = RGBColor(0x2E, 0x4A, 0x7A)
    h3.font.bold = True
    h3.paragraph_format.space_before = Pt(12)
    h3.paragraph_format.space_after = Pt(6)
    h3.paragraph_format.page_break_before = False

def add_body(doc, text):
    """Add a body paragraph."""
    p = doc.add_paragraph(text)
    p.style = doc.styles['Normal']
    return p

def add_body_bold_prefix(doc, bold_text, normal_text):
    """Add body paragraph with bold prefix."""
    p = doc.add_paragraph()
    run = p.add_run(bold_text)
    run.bold = True
    run.font.name = 'Calibri'
    run.font.size = Pt(11)
    run = p.add_run(normal_text)
    run.font.name = 'Calibri'
    run.font.size = Pt(11)
    return p

def add_bullet(doc, text, level=0):
    """Add a bullet point."""
    p = doc.add_paragraph(text, style='List Bullet')
    p.paragraph_format.left_indent = Inches(0.5 + level * 0.25)
    return p

# ────────────────────────── MAIN ──────────────────────────

def generate_report():
    doc = Document()

    # ── Page setup ──
    for section in doc.sections:
        section.top_margin = Cm(2.54)
        section.bottom_margin = Cm(2.54)
        section.left_margin = Cm(3.0)
        section.right_margin = Cm(2.54)

    set_normal_style(doc)
    configure_heading_styles(doc)

    # Remove page break from Heading 1 for the first heading (cover page content)
    # We'll handle page breaks manually

    # ═══════════════════════════════════════════════════════
    # COVER PAGE
    # ═══════════════════════════════════════════════════════

    # Spacer
    for _ in range(4):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)

    # University/Course info (placeholder)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("UNIVERSITY NAME")
    run.font.size = Pt(14)
    run.font.name = 'Calibri'
    run.font.color.rgb = RGBColor(0x44, 0x44, 0x44)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("Faculty of Electrical & Electronics Engineering")
    run.font.size = Pt(12)
    run.font.name = 'Calibri'
    run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)

    # Spacer
    for _ in range(2):
        doc.add_paragraph()

    # Title
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("PROJECT REPORT")
    run.font.size = Pt(16)
    run.bold = True
    run.font.name = 'Calibri'
    run.font.color.rgb = RGBColor(0x1F, 0x38, 0x64)

    doc.add_paragraph()

    # Project name
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(6)
    run = p.add_run("Ali Baba and the Polyglotta")
    run.font.size = Pt(28)
    run.bold = True
    run.font.name = 'Calibri'
    run.font.color.rgb = RGBColor(0x1F, 0x38, 0x64)

    # Subtitle
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("On-Device Multilingual Keyword Recognition\nfor Smart Door Lock Control")
    run.font.size = Pt(14)
    run.font.name = 'Calibri'
    run.font.color.rgb = RGBColor(0x55, 0x55, 0x55)
    run.italic = True

    # Spacer
    for _ in range(4):
        doc.add_paragraph()

    # Author info
    info_lines = [
        ("Course:", "[Course Name]"),
        ("Instructor:", "[Instructor Name]"),
        ("Student:", "[Student Name — Student ID]"),
        ("Date:", "May 2026"),
    ]
    for label, value in info_lines:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(label + "  ")
        run.bold = True
        run.font.size = Pt(12)
        run.font.name = 'Calibri'
        run = p.add_run(value)
        run.font.size = Pt(12)
        run.font.name = 'Calibri'
        run.font.color.rgb = RGBColor(0x33, 0x33, 0x33)

    # Page break after cover
    doc.add_page_break()

    # ═══════════════════════════════════════════════════════
    # TABLE OF CONTENTS placeholder
    # ═══════════════════════════════════════════════════════

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("TABLE OF CONTENTS")
    run.font.size = Pt(18)
    run.bold = True
    run.font.name = 'Calibri'
    run.font.color.rgb = RGBColor(0x1F, 0x38, 0x64)

    doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("[Right-click → Update Field to generate Table of Contents after editing in Word]")
    run.font.size = Pt(10)
    run.font.color.rgb = RGBColor(0x99, 0x99, 0x99)
    run.italic = True

    # Insert TOC field code
    p = doc.add_paragraph()
    fldChar1 = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>')
    run1 = p.add_run()
    run1._r.append(fldChar1)
    instrText = parse_xml(f'<w:instrText {nsdecls("w")} xml:space="preserve"> TOC \\o "1-3" \\h \\z \\u </w:instrText>')
    run2 = p.add_run()
    run2._r.append(instrText)
    fldChar2 = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="separate"/>')
    run3 = p.add_run()
    run3._r.append(fldChar2)
    run4 = p.add_run("(Table of Contents will appear here — press Ctrl+A, then F9 in Word to update)")
    run4.font.color.rgb = RGBColor(0x99, 0x99, 0x99)
    fldChar3 = parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>')
    run5 = p.add_run()
    run5._r.append(fldChar3)

    # ═══════════════════════════════════════════════════════
    # 1. ABSTRACT
    # ═══════════════════════════════════════════════════════

    doc.add_heading('1. Abstract', level=1)

    add_body(doc,
        'This report presents the design, implementation, and testing of "Ali Baba and the Polyglotta" — '
        'an embedded keyword recognition system that authenticates a spoken passphrase, regardless of language, '
        'and controls a digital door lock. The system runs entirely on an STM32F407VG Discovery board '
        '(ARM Cortex-M4F, 168 MHz) with no server dependency.'
    )
    add_body(doc,
        'The MCU hosts the complete signal processing pipeline: PDM-to-PCM conversion from the on-board '
        'MP45DT02 MEMS microphone, noise suppression via a 2nd-order Butterworth high-pass filter, '
        'voice activity detection, and neural network inference using an Edge Impulse TinyML model '
        '(MFCC + CNN, Int8 quantized). The system recognizes the passphrase "Open Sesame" in three languages — '
        'Vietnamese ("Vừng ơi mở ra"), English ("Open Sesame"), and German ("Sesam öffne dich") — '
        'and actuates a virtual door lock through an authenticated USB CDC protocol with hardware CRC32 '
        'signature verification.'
    )
    add_body(doc,
        'Upon rejection, the system performs on-device spectral analysis (Zero Crossing Rate, Short-Time Energy) '
        'and transmits diagnostic data to a companion Web Dashboard for advanced analysis including '
        'FFT spectrum, log-frequency spectrogram, pitch contour tracking, and Dynamic Time Warping (DTW) '
        'syllable-level pronunciation matching. The diagnostic feedback distinguishes between mispronunciation '
        'and incorrect passphrase, providing actionable guidance to the user.'
    )

    # ═══════════════════════════════════════════════════════
    # 2. INTRODUCTION
    # ═══════════════════════════════════════════════════════

    doc.add_heading('2. Introduction', level=1)

    doc.add_heading('2.1. Project Motivation', level=2)
    add_body(doc,
        'Voice-controlled access systems are increasingly deployed in smart home and IoT applications. '
        'However, most commercial solutions rely on cloud-based speech recognition services, introducing '
        'latency, privacy concerns, and dependency on internet connectivity. This project demonstrates '
        'that a complete keyword spotting (KWS) pipeline — from raw microphone input to authenticated '
        'lock actuation — can run entirely on a low-cost embedded microcontroller.'
    )

    doc.add_heading('2.2. Project Objectives', level=2)
    add_body(doc, 'The project aims to fulfill the following ten functional requirements:')

    objectives = [
        ("Microcontroller", "On-device inference host for the full audio processing pipeline."),
        ("Speech Activity Detection", "Distinguish speech frames from background silence before processing begins."),
        ("Noise Cancellation", "Pre-process the raw audio waveform to suppress ambient interference."),
        ("Audio Acquisition", "Capture the spoken passphrase following speech activity confirmation."),
        ("Keyword Detection", "On-device TinyML model verifies the target passphrase (e.g., \"Open Sesame\")."),
        ("Language-Agnostic Matching", 'Model accepts phonetically equivalent passphrases across languages '
         '(e.g., "Vừng ơi mở ra", "Open Sesame", "Sesam öffne dich").'),
        ("Lock Communication", "MCU dispatches an authenticated open/close command to the door lock over a digital interface."),
        ("Access Granted", "Door lock actuates on successful keyword match."),
        ("Rejection Analysis", "On failed match, run local spectral analysis to classify the rejection cause."),
        ("Diagnostic Feedback", "Report whether rejection was due to mispronunciation or an incorrect passphrase entirely."),
    ]

    for i, (title, desc) in enumerate(objectives, 1):
        add_body_bold_prefix(doc, f"  {i}.  {title}: ", desc)

    doc.add_heading('2.3. Scope', level=2)
    add_body(doc,
        'The project scope covers the embedded firmware (bare-metal C/C++ on STM32), the Edge Impulse '
        'machine learning model (training, quantization, and deployment), and a companion Python-based '
        'Web Dashboard for real-time monitoring, spectral visualization, and diagnostic feedback. '
        'Physical lock actuation is replaced by a virtual actuator on the web interface due to the '
        'academic nature of the project.'
    )

    # ═══════════════════════════════════════════════════════
    # 3. HARDWARE DESIGN
    # ═══════════════════════════════════════════════════════

    doc.add_heading('3. Hardware Design', level=1)

    doc.add_heading('3.1. Hardware Platform', level=2)

    create_styled_table(doc,
        ["Component", "Specification"],
        [
            ["Board", "STM32F407VG-DISC1 (STM32F407VGTx, LQFP100)"],
            ["MCU Core", "ARM Cortex-M4F with FPU, 168 MHz"],
            ["SRAM", "128 KB main SRAM + 64 KB CCMRAM (Core-Coupled)"],
            ["Flash", "1 MB"],
            ["Microphone", "MP45DT02 (on-board PDM MEMS microphone)"],
            ["PC Interface", "USB OTG FS — CDC Virtual COM Port (VID:1155, PID:22336)"],
            ["LED Indicators", "PD12 (Green/Open), PD13 (Orange/VAD), PD14 (Red/Lockout), PD15 (Blue/DMA)"],
            ["User Button", "PA0 (Blue Push Button — manual lock trigger)"],
        ],
        col_widths=[2.0, 4.5]
    )

    add_image_placeholder(doc, "[Insert photo of the STM32F407VG-DISC1 board]")
    add_figure_caption(doc, "3.1", "STM32F407VG Discovery board used in this project")

    doc.add_heading('3.2. Peripheral Configuration', level=2)

    doc.add_heading('3.2.1. I2S Interface (Microphone)', level=3)
    add_body(doc,
        'The MP45DT02 PDM microphone is connected via the I2S2 peripheral in Half-Duplex Master '
        '(Receive Only) mode. The audio frequency is configured at 64 kHz to generate a stable '
        '2.048 MHz PDM clock, which is then decimated by a factor of 128 to produce 16 kHz PCM output.'
    )

    create_styled_table(doc,
        ["Parameter", "Value", "Rationale"],
        [
            ["Mode", "Half-Duplex Master (Receive Only)", "Single PDM mic input"],
            ["Audio Frequency", "64 kHz", "Generates 2.048 MHz PDM clock after ×2 I2S"],
            ["Data Format", "16 Bits on 16 Bits Frame", "Standard I2S format"],
            ["I2S Clock Source", "PLLI2S (51.2 MHz)", "0.0% frequency error"],
            ["GPIO Speed (PB10, PC3)", "VERY_HIGH", "Prevents signal rounding at 2 MHz"],
        ],
        col_widths=[1.8, 2.5, 2.5]
    )

    doc.add_heading('3.2.2. DMA Configuration', level=3)
    add_body(doc,
        'DMA1 Stream 3 is configured in Circular mode for continuous audio capture without CPU '
        'intervention. The Half-Complete and Transfer-Complete interrupts trigger the DSP pipeline.'
    )

    create_styled_table(doc,
        ["Parameter", "Value"],
        [
            ["DMA Stream", "DMA1 Stream 3 (SPI2_RX)"],
            ["Direction", "Peripheral → Memory"],
            ["Mode", "Circular"],
            ["Priority", "Very High (Preemption: 5)"],
            ["Data Width", "Half Word (16-bit)"],
            ["Memory Increment", "Enabled"],
            ["FIFO", "Disabled"],
        ],
        col_widths=[2.5, 4.0]
    )

    doc.add_heading('3.2.3. USB OTG FS (CDC Virtual COM Port)', level=3)
    add_body(doc,
        'The USB On-The-Go Full Speed peripheral is configured in Device-Only mode with the '
        'Communication Device Class (CDC) to create a virtual serial port for data exchange with the PC.'
    )

    doc.add_heading('3.2.4. Hardware CRC32', level=3)
    add_body(doc,
        'The on-chip CRC calculation unit (polynomial: 0x04C11DB7, initial value: 0xFFFFFFFF) '
        'is used to compute 32-bit cryptographic signatures for the authenticated communication protocol.'
    )

    doc.add_heading('3.3. System Clock Configuration', level=2)

    create_styled_table(doc,
        ["Clock Domain", "Frequency", "Source"],
        [
            ["HSE Oscillator", "8 MHz", "Crystal/Ceramic Resonator"],
            ["SYSCLK / HCLK", "168 MHz", "PLL (/8 × 336 /2)"],
            ["APB1", "42 MHz", "HCLK /4"],
            ["APB2", "84 MHz", "HCLK /2"],
            ["PLLI2S Output", "51.2 MHz", "PLLI2SN=256, PLLI2SR=5"],
            ["I2S Clock Error", "0.0%", "Exact match for 64 kHz audio"],
            ["HAL Timebase", "TIM6", "Avoids SysTick conflict with Edge Impulse SDK"],
        ],
        col_widths=[2.0, 1.8, 3.0]
    )

    doc.add_heading('3.4. Memory Layout', level=2)
    add_body(doc,
        'The 2.5-second inference ring buffer (40,000 samples × 2 bytes = 80 KB) exceeds the 64 KB '
        'CCMRAM capacity. To solve this, the buffer is split across two physical memory regions '
        'and accessed through a virtual addressing function:'
    )

    create_styled_table(doc,
        ["Region", "Address", "Size", "Content"],
        [
            ["CCMRAM", "0x10000000", "60 KB (30,000 samples)", "Primary ring buffer — CPU-coupled, fastest access"],
            ["SRAM1", "0x20000000", "20 KB (10,000 samples)", "Secondary ring buffer partition"],
            ["Flash", "0x08000000", "~50-80 KB", "Edge Impulse model weights (Int8 quantized)"],
            ["SRAM1", "0x20000000", "~8 KB", "USB CDC stack + heap"],
            ["SRAM1", "0x20000000", "~4.5 KB", "PDM buffer (4 KB) + PCM buffer (0.5 KB)"],
        ],
        col_widths=[1.2, 1.3, 1.8, 2.8]
    )

    add_body(doc,
        'The virtual array functions virtual_array_set() and virtual_array_get() transparently '
        'map linear indices to the correct physical memory region, allowing the Edge Impulse SDK '
        'to access the entire 40,000-sample buffer as a single contiguous array.'
    )

    add_image_placeholder(doc, "[Insert memory map diagram showing CCMRAM + SRAM split]")
    add_figure_caption(doc, "3.2", "Memory layout: Ring buffer split across CCMRAM (60 KB) and SRAM1 (20 KB)")

    # ═══════════════════════════════════════════════════════
    # 4. SOFTWARE DESIGN
    # ═══════════════════════════════════════════════════════

    doc.add_heading('4. Software Design', level=1)

    doc.add_heading('4.1. Signal Processing Pipeline', level=2)
    add_body(doc, 'The complete audio processing pipeline is implemented in firmware and executes '
        'entirely within DMA interrupt handlers to achieve zero packet loss:')

    add_body(doc,
        '    MP45DT02 (PDM) → I2S2 + DMA Circular → PDM→PCM (libPDMFilter, decimation ×128)\n'
        '    → High-Pass Filter (IIR Butterworth, Fc = 150 Hz) → VAD (energy threshold)\n'
        '    → Ring Buffer (40,000 samples, 2.5 s) → MFCC + CNN Inference (Edge Impulse SDK)\n'
        '    → State Machine → LED + USB CDC Output'
    )

    add_image_placeholder(doc, "[Insert signal processing pipeline block diagram]")
    add_figure_caption(doc, "4.1", "End-to-end signal processing pipeline on STM32F407VG")

    doc.add_heading('4.1.1. PDM-to-PCM Conversion', level=3)
    add_body(doc,
        'Raw PDM bitstream from the MP45DT02 microphone is captured at 2.048 MHz via I2S2. '
        'The ST-provided libPDMFilter library (libPDMFilter_CM4_GCC_wc32.a) performs '
        'decimation by a factor of 128 with a microphone gain of 16, converting 1024 PDM samples '
        'into 128 PCM samples at 16 kHz, 16-bit resolution. This conversion runs in the DMA '
        'half-complete and transfer-complete interrupt callbacks.'
    )

    doc.add_heading('4.1.2. Noise Cancellation — High-Pass Filter', level=3)
    add_body(doc,
        'A 2nd-order Butterworth IIR high-pass filter with cutoff frequency Fc = 150 Hz is applied '
        'in-place to the PCM samples immediately after PDM conversion. This removes low-frequency '
        'mechanical vibration, 50/60 Hz power line hum, and wind noise. The filter is implemented '
        'using Direct Form II Transposed structure with the following coefficients:'
    )

    create_styled_table(doc,
        ["Coefficient", "Value"],
        [
            ["B0", "0.95920315"],
            ["B1", "−1.91840630"],
            ["B2", "0.95920315"],
            ["A1", "1.91674122"],
            ["A2", "−0.92007138"],
        ],
        col_widths=[2.0, 3.0]
    )

    add_body(doc,
        'Output values are clamped to the 16-bit signed integer range [−32768, +32767] to prevent '
        'arithmetic overflow. Filter state variables (w1, w2) are preserved across blocks for '
        'continuity.'
    )

    doc.add_heading('4.1.3. Voice Activity Detection (VAD)', level=3)
    add_body(doc,
        'VAD determines whether a block of 128 PCM samples contains speech or silence/noise. '
        'The algorithm computes the Mean Absolute Amplitude Energy of each block and compares '
        'it against an empirically tuned threshold:'
    )

    create_styled_table(doc,
        ["Parameter", "Value", "Rationale"],
        [
            ["VAD Threshold", "1000", "Empirically tuned: background noise ~800, speech ~1000–10000"],
            ["Hangover Blocks", "50 blocks (~400 ms)", "Prevents flickering between syllables"],
            ["Block Size", "128 samples (8 ms)", "Matches PDM decimation output"],
        ],
        col_widths=[1.8, 2.2, 3.0]
    )

    add_body(doc,
        'When energy exceeds the threshold, VAD becomes active and remains active for at least '
        '50 additional blocks (hangover period) after energy drops below threshold, preventing '
        'false deactivation during natural pauses between syllables. The Orange LED (PD13) provides '
        'real-time visual indication of VAD state.'
    )

    doc.add_heading('4.1.4. Interrupt-Driven Architecture', level=3)
    add_body(doc,
        'A critical design decision was to execute the entire DSP pipeline (PDM→PCM conversion, '
        'high-pass filtering, VAD, and ring buffer insertion) inside the DMA interrupt handlers '
        'rather than in the main loop. This prevents audio data loss during inference computation.'
    )

    add_body_bold_prefix(doc, "Problem: ",
        'Neural network inference takes approximately 130 ms on the main loop. During this period, '
        'DMA interrupts fire every 16 ms, but PDM data is not decoded in time, causing approximately '
        '8 consecutive audio blocks (~128 ms) to be lost. The ring buffer develops gaps, and the model '
        'incorrectly classifies speech as noise.'
    )

    add_body_bold_prefix(doc, "Solution: ",
        'By executing the DSP pipeline in the DMA ISR (audio_pdm_half_callback and '
        'audio_pdm_full_callback), each interrupt preempts the inference computation to insert '
        'fresh audio data into the ring buffer. ISR execution takes only ~0.3 ms, achieving '
        '0% packet loss rate.'
    )

    add_image_placeholder(doc, "[Insert timing diagram: DMA ISR preempting inference on main loop]")
    add_figure_caption(doc, "4.2", "Interrupt-driven DSP pipeline ensures zero audio packet loss during inference")

    doc.add_heading('4.2. Machine Learning Model', level=2)

    doc.add_heading('4.2.1. Edge Impulse Configuration', level=3)

    create_styled_table(doc,
        ["Parameter", "Value"],
        [
            ["Platform", "Edge Impulse Studio (Project ID: 1014193)"],
            ["DSP Block", "MFCC (13 cepstral coefficients, 32 Mel filters, FFT length 256)"],
            ["Frame Length / Stride", "20 ms / 20 ms"],
            ["Low Frequency Cutoff", "150 Hz"],
            ["Input Window", "2500 ms = 40,000 samples @ 16 kHz"],
            ["NN Input Features", "1,625 MFCC features per inference window"],
            ["Neural Network", "MFCC + CNN (EON Compiled)"],
            ["Quantization", "Int8 (4× model size reduction)"],
            ["TFLite Arena Size", "8,608 bytes"],
            ["Target Platform", "Cortex-M4F"],
        ],
        col_widths=[2.5, 4.0]
    )

    doc.add_heading('4.2.2. Classification Labels', level=3)
    add_body(doc, 'The model classifies audio into five categories:')

    create_styled_table(doc,
        ["Class Label", "Language", "Description"],
        [
            ["vung_oi_mo_ra_vn", "Vietnamese 🇻🇳", '"Vừng ơi mở ra" — Primary keyword'],
            ["open_sesame_en", "English 🇬🇧", '"Open Sesame" — English equivalent'],
            ["sesam_oeffne_dich_de", "German 🇩🇪", '"Sesam öffne dich" — German equivalent'],
            ["noise", "—", "Environmental noise (fan, air conditioner, traffic)"],
            ["unknown", "—", "Non-target speech, wrong keywords, silence"],
        ],
        col_widths=[2.3, 1.5, 3.2]
    )

    doc.add_heading('4.2.3. Training Data', level=3)
    add_body(doc,
        'All keyword samples were recorded directly through the on-board MP45DT02 microphone '
        'to ensure the model learns the specific acoustic characteristics of the target hardware. '
        'Data collection covered multiple speakers, distances (30 cm, 50 cm, 1 m), speaking speeds, '
        'and environments (quiet room, room with fan/air conditioner). Edge Impulse\'s built-in '
        'augmentation (background noise, time stretch ±10%, pitch shift, reverb) expanded the '
        'effective training set.'
    )

    add_image_placeholder(doc, "[Insert screenshot of Edge Impulse Studio — Training data overview]")
    add_figure_caption(doc, "4.3", "Edge Impulse Studio training data distribution across five classes")

    add_image_placeholder(doc, "[Insert screenshot of Edge Impulse Studio — Model accuracy / confusion matrix]")
    add_figure_caption(doc, "4.4", "Model accuracy and confusion matrix from Edge Impulse training")

    doc.add_heading('4.3. State Machine', level=2)
    add_body(doc,
        'The system operates as a three-state finite state machine controlling the door lock:'
    )

    create_styled_table(doc,
        ["State", "LED Indication", "Behavior"],
        [
            ["LOCKED", "All LEDs off (standby)", "Continuously listens; runs inference when VAD detects speech"],
            ["UNLOCKED", "Green LED (PD12) ON", "Door open; inference disabled; holds indefinitely until User Button pressed"],
            ["PENALTY", "Red LED (PD14) ON for 3 s", "Triggered after 5 consecutive failures; all inference blocked; auto-returns to LOCKED"],
        ],
        col_widths=[1.3, 2.0, 3.8]
    )

    add_body(doc,
        'The confidence threshold for transitioning from LOCKED to UNLOCKED is 85%. '
        'An Inference Guard prevents race conditions by ignoring new inference requests when the system '
        'is already in the UNLOCKED or PENALTY state.'
    )

    add_image_placeholder(doc, "[Insert state machine diagram: LOCKED ↔ UNLOCKED ↔ PENALTY]")
    add_figure_caption(doc, "4.5", "Three-state finite state machine for door lock control")

    doc.add_heading('4.4. Authenticated Communication Protocol', level=2)
    add_body(doc,
        'All messages from the MCU to the PC are authenticated using hardware CRC32 signatures '
        'to prevent spoofing and replay attacks. Each message includes a monotonically increasing '
        'counter and a 32-bit signature computed as:'
    )
    add_body(doc,
        '    signature = CRC32([Command_ID, Counter, Pre-Shared_Key])\n'
        '    Pre-Shared Key = 0x51554E47 ("QUNG")'
    )

    doc.add_heading('4.4.1. Message Formats', level=3)

    create_styled_table(doc,
        ["Event", "Format", "Cmd ID"],
        [
            ["System Boot", "SYSTEM_BOOT:<counter>:<signature>", "0"],
            ["Door Unlocked", "DOOR_UNLOCKED:<counter>:<signature>:<confidence>", "1"],
            ["Door Locked", "DOOR_LOCKED:<counter>:<signature>", "2"],
            ["Door Rejected", "DOOR_REJECTED:<counter>:<sig>:<reason>:<conf>:<zcr>:<ste>", "3"],
        ],
        col_widths=[1.3, 4.0, 0.8]
    )

    doc.add_heading('4.4.2. Security Measures', level=3)
    add_bullet(doc, "Hardware CRC32: Polynomial 0x04C11DB7, computed by the on-chip CRC unit (zero CPU overhead).")
    add_bullet(doc, "Replay Attack Prevention: PC backend only accepts messages with counter > last_counter. The counter resets to 0 on SYSTEM_BOOT.")
    add_bullet(doc, "Signature Verification: PC backend independently computes the expected CRC32 using the same algorithm and shared key, and rejects mismatched signatures.")

    doc.add_heading('4.5. Audio Dump Protocol', level=2)
    add_body(doc,
        'When the confidence score exceeds 50%, the MCU transmits the complete 2.5-second audio buffer '
        '(40,000 samples = 80,000 bytes) over USB CDC for offline analysis:'
    )
    add_bullet(doc, 'Header: START_AUDIO_DUMP:<scores>:<sample_count>')
    add_bullet(doc, 'Payload: Raw PCM 16-bit data in 512-byte chunks (non-blocking transmission)')
    add_bullet(doc, 'Footer: END_AUDIO_DUMP')
    add_body(doc,
        'The PC backend automatically saves the dump as a standard WAV file (mono, 16 kHz, 16-bit) '
        'and categorizes it into inferences/confident/ (≥85%) or inferences/uncertain/ (50%–84%) '
        'subdirectories, organized by detected language.'
    )

    # ═══════════════════════════════════════════════════════
    # 5. REJECTION ANALYSIS & DIAGNOSTIC FEEDBACK
    # ═══════════════════════════════════════════════════════

    doc.add_heading('5. Rejection Analysis and Diagnostic Feedback', level=1)

    doc.add_heading('5.1. On-Device Spectral Metrics (MCU)', level=2)
    add_body(doc,
        'When inference confidence is below 85%, the MCU computes two spectral metrics over the '
        'entire 40,000-sample buffer before transmitting the rejection message:'
    )

    create_styled_table(doc,
        ["Metric", "Computation", "Purpose"],
        [
            ["ZCR (Zero Crossing Rate)", "Count of sign changes across 40,000 samples", "Distinguish voiced speech (low ZCR) from noise (high ZCR)"],
            ["STE (Short-Time Energy)", "Mean absolute amplitude over 40,000 samples", "Distinguish silence (low STE) from active speech (high STE)"],
        ],
        col_widths=[1.5, 2.5, 3.0]
    )

    doc.add_heading('5.2. Three-Level Diagnostic Classification (MCU)', level=2)
    add_body(doc, 'The MCU classifies rejection causes into three categories based on score thresholds:')

    create_styled_table(doc,
        ["Condition", "Reason Tag", "Interpretation"],
        [
            ["Keyword score 0.50–0.84", "mispronunciation", "User spoke approximately correct but unclear"],
            ["Keyword score <0.50 & unknown >0.50", "incorrect_passphrase", "User spoke a completely wrong phrase"],
            ["Otherwise", "noise", "Environmental noise or silence detected"],
        ],
        col_widths=[2.2, 1.8, 3.0]
    )

    doc.add_heading('5.3. Advanced Spectral Analysis (PC Backend)', level=2)
    add_body(doc,
        'The Python backend (analyzer.py) performs comprehensive spectral analysis on dumped WAV files:'
    )

    create_styled_table(doc,
        ["Analysis", "Method", "Output"],
        [
            ["FFT Spectrum", "np.fft.rfft, 0–5 kHz, dB scale", "Frequency distribution of the audio signal"],
            ["Log-F Spectrogram", "STFT (512 FFT, 256 hop), 40 log-spaced bins 80–5000 Hz", "Time-frequency visualization with enhanced low-freq detail"],
            ["Pitch Contour (F₀)", "Autocorrelation, 70–450 Hz, median smoothing", "Fundamental frequency tracking for voicing analysis"],
            ["Energy Envelope", "Frame-by-frame RMS, raw scale 0–5000", "Visual correlation with VAD threshold (1000)"],
            ["Spectral Band Ratios", "Low-Mid (150–300 Hz), Speech (300–4000 Hz), High (>4 kHz)", "Speech-to-noise dominance estimation"],
            ["Spectral Flatness", "Geometric/Arithmetic mean ratio on 300–3000 Hz band", "Detect white noise vs. harmonic speech"],
            ["DTW Template Matching", "Log-Mel spectrogram (26 bands) + Dynamic Time Warping", "Pronunciation similarity scoring per syllable"],
        ],
        col_widths=[1.5, 2.8, 2.8]
    )

    doc.add_heading('5.4. Syllable-Level Pronunciation Feedback', level=2)
    add_body(doc,
        'The DTW matching engine compares the user\'s audio against pre-recorded reference templates '
        'and segments the alignment path into syllable regions to pinpoint exactly which syllable '
        'was mispronounced:'
    )

    create_styled_table(doc,
        ["Language", "Syllable Segmentation"],
        [
            ["Vietnamese", '"Vừng" [0–25%] → "ơi" [25–50%] → "mở" [50–72%] → "ra" [72–100%]'],
            ["English", '"Open" [0–40%] → "Se-" [40–65%] → "-sa-" [65–80%] → "-me" [80–100%]'],
            ["German", '"Sesam" [0–40%] → "öffne" [40–70%] → "dich" [70–100%]'],
        ],
        col_widths=[1.5, 5.0]
    )

    add_body(doc,
        'Each syllable receives an individual similarity score displayed with a color-coded scale: '
        'Green (≥80%), Yellow (65–79%), Red (<65%). This allows the user to identify and correct '
        'specific pronunciation errors.'
    )

    add_image_placeholder(doc, "[Insert screenshot of Web Dashboard showing syllable-level DTW analysis]")
    add_figure_caption(doc, "5.1", "Syllable-level DTW pronunciation analysis on the Web Dashboard")

    # ═══════════════════════════════════════════════════════
    # 6. WEB DASHBOARD
    # ═══════════════════════════════════════════════════════

    doc.add_heading('6. Web Dashboard', level=1)

    doc.add_heading('6.1. Technology Stack', level=2)

    create_styled_table(doc,
        ["Layer", "Technology"],
        [
            ["Frontend", "HTML5 + Vanilla JavaScript + CSS3 (Glassmorphic Dark UI)"],
            ["Backend", "FastAPI (Python) + PySerial + WebSocket"],
            ["Typography", 'Google Font "Outfit" / "Inter"'],
            ["Visualization", "HTML5 Canvas (Waveform, FFT Spectrum, 2D Log-F Spectrogram)"],
            ["Serial Communication", "PySerial — auto-detection of STM32 Virtual ComPort"],
        ],
        col_widths=[1.8, 5.0]
    )

    doc.add_heading('6.2. User Interface Components', level=2)

    add_body_bold_prefix(doc, "A. Connection Status: ",
        'LED badge with pulsing animation — Connected (blue) / Disconnected (red).'
    )
    add_body_bold_prefix(doc, "B. Virtual Actuator — Cave of Wonders: ",
        'A mythological lion head gate rendered as inline SVG (320×320 px), inspired by the Cave of Wonders from Aladdin. '
        'The lion\'s eyes and jaw animate based on lock state: blue glow (LOCKED), green glow with jaw open (UNLOCKED), '
        'red flash with shake effect (PENALTY). The open mouth reveals cuisine landmarks corresponding to the detected language '
        '(Vietnamese, English, German).'
    )
    add_body_bold_prefix(doc, "C. Confidence Level & Diagnostics: ",
        'Animated progress bar (0–100%) with color coding. Diagnostic panel shows rejection reason and actionable feedback in natural language.'
    )
    add_body_bold_prefix(doc, "D. Spectral Visualization (Three Canvases): ",
        '(1) Time-domain waveform [0.0s–2.5s, amplitude ±1.0]; '
        '(2) FFT Spectrum [0–5 kHz, −80 to 0 dB]; '
        '(3) Log-F Spectrogram with pitch contour overlay and RMS energy envelope.'
    )
    add_body_bold_prefix(doc, "E. Event Log: ",
        'Scrollable history of all door events (boot, unlock, lock, reject) with timestamps, '
        'counter values, and CRC32 signature validation status.'
    )
    add_body_bold_prefix(doc, "F. Inference History: ",
        'Clickable list of saved WAV recordings, sortable by date and category (confident/uncertain), '
        'with detailed spectral analysis on click.'
    )

    add_image_placeholder(doc, "[Insert full screenshot of the Web Dashboard in LOCKED state]")
    add_figure_caption(doc, "6.1", "Web Dashboard — LOCKED state with spectral analysis panels")

    add_image_placeholder(doc, "[Insert screenshot of the Web Dashboard in UNLOCKED state — Cave of Wonders open]")
    add_figure_caption(doc, "6.2", "Web Dashboard — UNLOCKED state showing Cave of Wonders virtual actuator")

    add_image_placeholder(doc, "[Insert screenshot showing spectral visualization: Waveform, FFT, Spectrogram]")
    add_figure_caption(doc, "6.3", "Spectral visualization panel showing waveform, FFT spectrum, and log-frequency spectrogram")

    # ═══════════════════════════════════════════════════════
    # 7. RESULTS AND TESTING
    # ═══════════════════════════════════════════════════════

    doc.add_heading('7. Results and Testing', level=1)

    doc.add_heading('7.1. Inference Accuracy on Hardware', level=2)
    add_body(doc,
        'The following table summarizes real on-device inference results captured during testing. '
        'All audio was recorded through the on-board MP45DT02 microphone and classified by the '
        'Int8-quantized TFLite model running on the STM32F407VG:'
    )

    create_styled_table(doc,
        ["Timestamp", "Language", "Keyword", "Confidence", "Result"],
        [
            ["2026-05-29 19:27:57", "Vietnamese", "Vừng ơi mở ra", "99%", "✅ Access Granted"],
            ["2026-05-29 19:29:14", "Vietnamese", "Vừng ơi mở ra", "90%", "✅ Access Granted"],
            ["2026-05-29 19:33:50", "Vietnamese", "Vừng ơi mở ra", "94%", "✅ Access Granted"],
            ["2026-05-29 19:42:00", "English", "Open Sesame", "99%", "✅ Access Granted"],
            ["2026-05-29 19:35:26", "German", "Sesam öffne dich", "95%", "✅ Access Granted"],
            ["2026-05-29 19:44:38", "German", "Sesam öffne dich", "97%", "✅ Access Granted"],
            ["2026-05-30 12:45:16", "Vietnamese", "Vừng ơi mở ra", "94%", "✅ Access Granted"],
            ["2026-05-30 13:17:08", "Vietnamese", "Vừng ơi mở ra", "87%", "✅ Access Granted"],
        ],
        col_widths=[1.5, 1.0, 1.5, 1.0, 1.3]
    )

    add_body(doc,
        'Uncertain inference results (50%–84%) were also captured and saved for diagnostic analysis:'
    )

    create_styled_table(doc,
        ["Timestamp", "Language", "Confidence", "Diagnostic Result"],
        [
            ["2026-05-29 19:44:37", "English", "80%", "Near-match — mispronunciation"],
            ["2026-05-30 12:45:32", "Vietnamese", "66%", "Near-match — unclear syllables"],
        ],
        col_widths=[1.8, 1.3, 1.2, 2.8]
    )

    add_image_placeholder(doc, "[Insert screenshot showing inference results list on the Web Dashboard]")
    add_figure_caption(doc, "7.1", "Inference history on the Web Dashboard showing confident and uncertain results")

    doc.add_heading('7.2. Multilingual Recognition Results', level=2)
    add_body(doc, 'The system was successfully tested with all three target languages:')

    create_styled_table(doc,
        ["Language", "Successful Unlocks", "Peak Confidence", "Files Captured"],
        [
            ["Vietnamese (Vừng ơi mở ra)", "8", "99%", "8 confident + 2 uncertain"],
            ["English (Open Sesame)", "1", "99%", "1 confident + 1 uncertain"],
            ["German (Sesam öffne dich)", "2", "97%", "2 confident"],
        ],
        col_widths=[2.5, 1.5, 1.5, 1.8]
    )

    doc.add_heading('7.3. Key Performance Metrics', level=2)

    create_styled_table(doc,
        ["Metric", "Value"],
        [
            ["Audio Packet Loss Rate", "0% (interrupt-driven pipeline)"],
            ["DSP Processing Time (per block)", "~0.3 ms (128 samples)"],
            ["Inference Time (MFCC + CNN)", "~130 ms (40,000 samples)"],
            ["TFLite Arena Memory", "8,608 bytes"],
            ["Ring Buffer Total", "80 KB (CCMRAM 60 KB + SRAM 20 KB)"],
            ["Confidence Threshold", "≥85% for unlock"],
            ["Penalty Lockout Duration", "3 seconds after 5 consecutive failures"],
            ["USB CDC Data Rate", "80 KB audio dump in ~2 seconds"],
        ],
        col_widths=[3.0, 3.5]
    )

    # ═══════════════════════════════════════════════════════
    # 8. REQUIREMENTS FULFILLMENT SUMMARY
    # ═══════════════════════════════════════════════════════

    doc.add_heading('8. Requirements Fulfillment Summary', level=1)

    add_body(doc,
        'The following table maps each of the ten project requirements to the specific implementation '
        'evidence in the codebase:'
    )

    create_styled_table(doc,
        ["#", "Requirement", "Status", "Implementation Evidence"],
        [
            ["1", "Microcontroller", "✅ Done",
             "STM32F407VG Cortex-M4F @ 168 MHz; bare-metal firmware; Int8 TFLite model on-chip"],
            ["2", "Speech Activity Detection", "✅ Done",
             "VAD in audio_pipeline.c: energy threshold 1000, hangover 400 ms, Orange LED indicator"],
            ["3", "Noise Cancellation", "✅ Done",
             "IIR Butterworth HPF Fc=150 Hz in audio_pipeline.c: audio_filter_apply()"],
            ["4", "Audio Acquisition", "✅ Done",
             "I2S2 + DMA Circular + PDM→PCM; interrupt-driven pipeline; 0% packet loss"],
            ["5", "Keyword Detection", "✅ Done",
             "Edge Impulse SDK: MFCC + CNN, 5 classes, Int8 quantized, threshold 85%"],
            ["6", "Language-Agnostic Matching", "✅ Done",
             "3 languages: Vietnamese (99%), English (99%), German (97%) — tested on hardware"],
            ["7", "Lock Communication", "✅ Done",
             "Authenticated CDC Protocol: CRC32 signature + monotonic counter; replay attack prevention"],
            ["8", "Access Granted", "✅ Done",
             "3-state FSM (LOCKED/UNLOCKED/PENALTY); Green LED; Virtual Actuator on Web Dashboard"],
            ["9", "Rejection Analysis", "✅ Done",
             "MCU: ZCR + STE metrics; PC: FFT, Spectrogram, Pitch, DTW template matching"],
            ["10", "Diagnostic Feedback", "✅ Done",
             "3-level classification (mispronunciation/incorrect/noise); syllable-level DTW feedback"],
        ],
        col_widths=[0.3, 1.5, 0.7, 4.2]
    )

    # ═══════════════════════════════════════════════════════
    # 9. CONCLUSION
    # ═══════════════════════════════════════════════════════

    doc.add_heading('9. Conclusion', level=1)

    add_body(doc,
        'This project successfully demonstrates that a complete multilingual keyword recognition system '
        'with authenticated lock control can operate entirely on a resource-constrained ARM Cortex-M4F '
        'microcontroller. The STM32F407VG Discovery board runs the full signal processing pipeline — '
        'from raw PDM microphone input through noise filtering, voice activity detection, MFCC feature '
        'extraction, and neural network inference — without any cloud or server dependency.'
    )
    add_body(doc,
        'The system accurately recognizes the passphrase "Open Sesame" in three languages (Vietnamese, '
        'English, and German) with confidence scores consistently exceeding 85%, and provides detailed '
        'diagnostic feedback when recognition fails. The authenticated communication protocol using '
        'hardware CRC32 ensures integrity and prevents replay attacks.'
    )
    add_body(doc,
        'Key technical achievements include: (1) zero audio packet loss through an interrupt-driven '
        'DSP pipeline, (2) efficient memory utilization via CCMRAM/SRAM split addressing, (3) Int8 '
        'quantized TFLite inference with only 8,608 bytes of arena memory, and (4) comprehensive '
        'spectral diagnostics with syllable-level pronunciation analysis via DTW template matching.'
    )

    # ═══════════════════════════════════════════════════════
    # 10. REFERENCES
    # ═══════════════════════════════════════════════════════

    doc.add_heading('10. References', level=1)

    refs = [
        "[1]  STMicroelectronics, \"STM32F407VG Datasheet,\" RM0090 Reference Manual, 2024.",
        "[2]  STMicroelectronics, \"MP45DT02 MEMS Microphone Datasheet,\" DocID025101, 2014.",
        "[3]  Edge Impulse Inc., \"Edge Impulse Documentation — Keyword Spotting,\" https://docs.edgeimpulse.com/, 2026.",
        "[4]  STMicroelectronics, \"UM1472 — Discovery Kit with STM32F407VG MCU,\" User Manual, 2020.",
        "[5]  STMicroelectronics, \"PDMFilter Library — PDM to PCM Conversion,\" AN3998, 2016.",
        "[6]  H. Sakoe and S. Chiba, \"Dynamic programming algorithm optimization for spoken word recognition,\" "
             "IEEE Trans. on Acoustics, Speech, and Signal Processing, vol. 26, no. 1, pp. 43–49, 1978.",
        "[7]  S. Davis and P. Mermelstein, \"Comparison of parametric representations for monosyllabic word "
             "recognition in continuously spoken sentences,\" IEEE Trans. on Acoustics, Speech, and Signal Processing, "
             "vol. 28, no. 4, pp. 357–366, 1980.",
    ]
    for ref in refs:
        p = doc.add_paragraph(ref)
        p.paragraph_format.left_indent = Inches(0.5)
        p.paragraph_format.first_line_indent = Inches(-0.5)
        p.paragraph_format.space_after = Pt(4)
        for run in p.runs:
            run.font.size = Pt(10)
            run.font.name = 'Calibri'

    # ═══════════════════════════════════════════════════════
    # APPENDIX
    # ═══════════════════════════════════════════════════════

    doc.add_heading('Appendix A: Project File Structure', level=1)

    add_body(doc, 'The project is organized as follows:')

    structure_lines = [
        "Opensesame/",
        "├── Core/",
        "│   ├── Src/",
        "│   │   ├── main.c                  — Main entry point, peripheral initialization",
        "│   │   ├── audio_pipeline.c         — PDM→PCM, HPF, VAD, ring buffer, DMA callbacks",
        "│   │   ├── ei_wrapper.cpp            — Edge Impulse inference, state machine, USB protocol",
        "│   │   ├── crc.c                     — Hardware CRC32 initialization",
        "│   │   └── stm32f4xx_it.c            — Interrupt handlers (DMA callbacks)",
        "│   └── Inc/",
        "│       ├── audio_pipeline.h",
        "│       └── ei_wrapper.h",
        "├── edge-impulse-sdk/                — Edge Impulse C++ SDK (auto-generated)",
        "├── model-parameters/",
        "│   ├── model_metadata.h              — Model configuration macros",
        "│   └── model_variables.h             — Impulse definition and DSP config",
        "├── tflite-model/                    — Compiled TFLite model (Int8)",
        "├── web_dashboard/",
        "│   ├── main.py                       — FastAPI backend + Serial reader + WebSocket",
        "│   ├── analyzer.py                   — Spectral analysis, DTW, pitch tracking",
        "│   ├── static/",
        "│   │   ├── index.html                — Dashboard frontend",
        "│   │   ├── style.css                 — Glassmorphic dark theme",
        "│   │   ├── app.js                    — WebSocket client, Canvas rendering",
        "│   │   └── images/                   — Background + cuisine landmark images",
        "│   └── reference/                   — DTW reference WAV templates (3 languages)",
        "├── inferences/",
        "│   ├── confident/                    — Successfully recognized audio (≥85%)",
        "│   └── uncertain/                    — Near-match audio (50–84%)",
        "├── dataset/                          — Training data (5 classes)",
        "├── Opensesame.ioc                    — STM32CubeMX configuration",
        "├── CMakeLists.txt                    — Build configuration",
        "└── STM32F407XX_FLASH.ld              — Linker script (CCMRAM + SRAM sections)",
    ]

    p = doc.add_paragraph()
    for line in structure_lines:
        run = p.add_run(line + "\n")
        run.font.size = Pt(9)
        run.font.name = 'Consolas'

    # ── Save ──
    output_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "Ali_Baba_Project_Report.docx")
    doc.save(output_path)
    print(f"✅ Report saved to: {output_path}")
    return output_path


if __name__ == "__main__":
    generate_report()
