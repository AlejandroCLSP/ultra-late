"""
Fixture generator — creates minimal synthetic PDFs for Phase 2 extraction tests.

Run once to regenerate: python tests/fixtures/pdf_samples/create_fixtures.py
Output files committed to the repo so tests are deterministic.
"""

from fpdf import FPDF
from pathlib import Path

OUT = Path(__file__).parent


def make_simple_question_pdf(path: Path) -> None:
    """Single-column paper with two numbered questions."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)

    pdf.set_font("Helvetica", style="B", size=14)
    pdf.cell(0, 10, "AQA Chemistry A-level — Paper 1", ln=True)
    pdf.set_font("Helvetica", size=10)
    pdf.cell(0, 8, "Time allowed: 2 hours    Total marks: 105", ln=True)
    pdf.ln(4)

    pdf.set_font("Helvetica", style="B", size=12)
    pdf.cell(0, 8, "1", ln=False)
    pdf.set_font("Helvetica", size=12)
    pdf.set_x(20)
    pdf.multi_cell(
        0, 7,
        "State the meaning of the term relative atomic mass.",
        ln=True,
    )
    pdf.set_font("Helvetica", size=10)
    pdf.cell(0, 6, "[2 marks]", ln=True, align="R")
    pdf.ln(12)  # answer lines space

    pdf.set_font("Helvetica", style="B", size=12)
    pdf.cell(0, 8, "2", ln=False)
    pdf.set_font("Helvetica", size=12)
    pdf.set_x(20)
    pdf.multi_cell(
        0, 7,
        "This question is about atomic structure.\n"
        "A neutral atom of element X has 17 protons.",
    )
    pdf.ln(2)

    pdf.set_font("Helvetica", size=12)
    pdf.cell(10, 8, "", ln=False)
    pdf.cell(10, 8, "(a)", ln=False)
    pdf.set_x(30)
    pdf.multi_cell(0, 7, "State the number of electrons in an atom of X.")
    pdf.cell(0, 6, "[1 mark]", ln=True, align="R")
    pdf.ln(6)

    pdf.cell(10, 8, "", ln=False)
    pdf.cell(10, 8, "(b)", ln=False)
    pdf.set_x(30)
    pdf.multi_cell(0, 7, "State the number of neutrons in the most abundant isotope of X.")
    pdf.cell(0, 6, "[1 mark]", ln=True, align="R")
    pdf.ln(6)

    pdf.cell(10, 8, "", ln=False)
    pdf.cell(10, 8, "(c)", ln=False)
    pdf.set_x(30)
    pdf.multi_cell(
        0, 7,
        "Explain why atoms of X and its isotopes have the same chemical properties.",
    )
    pdf.cell(0, 6, "[2 marks]", ln=True, align="R")

    pdf.output(str(path))


def make_multipart_question_pdf(path: Path) -> None:
    """Paper with a multi-part question spanning two pages."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)

    pdf.set_font("Helvetica", style="B", size=14)
    pdf.cell(0, 10, "OCR A-Level Biology — Paper 2", ln=True)
    pdf.ln(4)

    pdf.set_font("Helvetica", style="B", size=12)
    pdf.cell(0, 8, "3", ln=False)
    pdf.set_font("Helvetica", size=12)
    pdf.set_x(20)
    pdf.multi_cell(
        0, 7,
        "The diagram below shows a section through a leaf.\n"
        "Use the diagram to answer the questions that follow.",
    )
    pdf.ln(20)  # space for diagram placeholder

    pdf.cell(10, 8, "", ln=False)
    pdf.cell(10, 8, "(a)", ln=False)
    pdf.set_x(30)
    pdf.multi_cell(0, 7, "Name the layer labelled A.")
    pdf.cell(0, 6, "[1 mark]", ln=True, align="R")
    pdf.ln(8)

    pdf.cell(10, 8, "", ln=False)
    pdf.cell(10, 8, "(b)", ln=False)
    pdf.set_x(30)
    pdf.multi_cell(0, 7, "Describe the role of the palisade mesophyll in photosynthesis.")
    pdf.cell(0, 6, "[3 marks]", ln=True, align="R")
    # Add more content so (c) falls on page 2
    for _ in range(14):
        pdf.ln(8)

    # Part (c) naturally flows to the next page
    pdf.cell(10, 8, "", ln=False)
    pdf.cell(10, 8, "(c)", ln=False)
    pdf.set_x(30)
    pdf.multi_cell(0, 7, "Explain how the structure of the leaf is adapted for efficient gas exchange.")
    pdf.cell(0, 6, "[4 marks]", ln=True, align="R")

    pdf.output(str(path))


def make_mcq_pdf(path: Path) -> None:
    """Short MCQ paper."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", style="B", size=14)
    pdf.cell(0, 10, "AQA Biology GCSE — Multiple Choice", ln=True)
    pdf.ln(4)

    questions = [
        (
            "1",
            "Which molecule is the monomer of proteins?",
            ["A  Glucose", "B  Amino acid", "C  Fatty acid", "D  Glycerol"],
        ),
        (
            "2",
            "What is the function of mitochondria?",
            ["A  Protein synthesis", "B  Cell division", "C  Respiration", "D  Photosynthesis"],
        ),
    ]
    for num, stem, options in questions:
        pdf.set_font("Helvetica", style="B", size=12)
        pdf.cell(10, 8, num, ln=False)
        pdf.set_font("Helvetica", size=12)
        pdf.set_x(20)
        pdf.multi_cell(0, 7, stem)
        pdf.ln(2)
        for opt in options:
            pdf.cell(20, 7, "", ln=False)
            pdf.cell(0, 7, opt, ln=True)
        pdf.cell(0, 6, "[1 mark]", ln=True, align="R")
        pdf.ln(4)

    pdf.output(str(path))


def make_equation_pdf(path: Path) -> None:
    """Paper with mathematical notation (substitutes for real symbol fonts)."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", style="B", size=14)
    pdf.cell(0, 10, "AQA A-Level Mathematics — Paper 1", ln=True)
    pdf.ln(4)

    pdf.set_font("Helvetica", style="B", size=12)
    pdf.cell(0, 8, "1", ln=False)
    pdf.set_font("Helvetica", size=12)
    pdf.set_x(20)
    pdf.multi_cell(
        0, 7,
        "Find the value of x given that 2x^2 - 5x + 3 = 0",
    )
    pdf.cell(0, 6, "[3 marks]", ln=True, align="R")
    pdf.ln(6)

    pdf.set_font("Helvetica", style="B", size=12)
    pdf.cell(0, 8, "2", ln=False)
    pdf.set_font("Helvetica", size=12)
    pdf.set_x(20)
    pdf.multi_cell(
        0, 7,
        "Given f(x) = x^3 + 2x^2 - x + 4, find f'(x).",
    )
    pdf.cell(0, 6, "[2 marks]", ln=True, align="R")
    pdf.ln(6)

    pdf.set_font("Helvetica", style="B", size=12)
    pdf.cell(0, 8, "3", ln=False)
    pdf.set_font("Helvetica", size=12)
    pdf.set_x(20)
    pdf.multi_cell(
        0, 7,
        u"The area under a curve is given by \u222b(2x + 1)dx. "
        u"Greek letters: \u03b1, \u03b2, \u03b3, \u03c9. "
        u"Operators: \u2211, \u221e, \u2202.",
    )
    pdf.cell(0, 6, "[4 marks]", ln=True, align="R")

    pdf.output(str(path))


def make_table_pdf(path: Path) -> None:
    """Paper with a data table."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", style="B", size=14)
    pdf.cell(0, 10, "AQA Chemistry GCSE — Data Response", ln=True)
    pdf.ln(4)

    pdf.set_font("Helvetica", style="B", size=12)
    pdf.cell(0, 8, "4", ln=False)
    pdf.set_font("Helvetica", size=12)
    pdf.set_x(20)
    pdf.multi_cell(0, 7, "The table shows the results of a rate experiment.")
    pdf.ln(4)

    # Draw a simple table
    col_w = [50, 50, 60]
    headers = ["Time (s)", "Volume (cm3)", "Rate (cm3/s)"]
    rows = [
        ["0", "0.0", "0.52"],
        ["10", "5.2", "0.48"],
        ["20", "10.0", "0.41"],
        ["30", "14.1", "0.33"],
    ]
    pdf.set_font("Helvetica", style="B", size=10)
    for i, h in enumerate(headers):
        pdf.cell(col_w[i], 8, h, border=1, ln=(i == len(headers) - 1))
    pdf.set_font("Helvetica", size=10)
    for row in rows:
        for i, cell in enumerate(row):
            pdf.cell(col_w[i], 8, cell, border=1, ln=(i == len(row) - 1))
    pdf.ln(4)

    pdf.set_font("Helvetica", size=12)
    pdf.cell(10, 8, "", ln=False)
    pdf.cell(10, 8, "(a)", ln=False)
    pdf.set_x(30)
    pdf.multi_cell(0, 7, "Describe the trend shown in the table.")
    pdf.cell(0, 6, "[2 marks]", ln=True, align="R")

    pdf.output(str(path))


if __name__ == "__main__":
    make_simple_question_pdf(OUT / "simple_questions.pdf")
    make_multipart_question_pdf(OUT / "multipart_question.pdf")
    make_mcq_pdf(OUT / "mcq_paper.pdf")
    make_equation_pdf(OUT / "equation_paper.pdf")
    make_table_pdf(OUT / "table_paper.pdf")
    print(f"Generated 5 fixture PDFs in {OUT}")
