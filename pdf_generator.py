import tempfile
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib import colors

def format_value(val):
    if isinstance(val, (int, float)):
        # Format as currency if it looks like a large number, but generic float formatting is safer
        return f"{val:,.2f}"
    return str(val)

def generate_pdf_report(result: dict) -> str:
    path = tempfile.mktemp(suffix=".pdf")
    c = canvas.Canvas(path, pagesize=letter)
    width, height = letter
    
    # Header
    c.setFont("Helvetica-Bold", 18)
    c.setFillColor(colors.darkblue)
    c.drawString(50, height - 50, "Aura - Autonomous Treasury Analyst")
    
    c.setFont("Helvetica-Bold", 14)
    c.setFillColor(colors.black)
    c.drawString(50, height - 80, "Detailed Financial Report")
    
    c.setLineWidth(1)
    c.line(50, height - 90, width - 50, height - 90)
    
    y_pos = height - 120
    
    if "current_metrics" in result:
        metrics = result["current_metrics"]
        for section_name, section_data in metrics.items():
            if y_pos < 100:  # New page if running out of space
                c.showPage()
                y_pos = height - 50
                
            c.setFont("Helvetica-Bold", 12)
            c.setFillColor(colors.darkslategray)
            c.drawString(50, y_pos, f"[{section_name.replace('_', ' ').upper()}]")
            y_pos -= 20
            
            if isinstance(section_data, dict):
                c.setFont("Helvetica", 11)
                c.setFillColor(colors.black)
                for key, val in section_data.items():
                    key_str = key.replace('_', ' ').title()
                    val_str = format_value(val)
                    c.drawString(70, y_pos, f"{key_str}:")
                    c.drawString(250, y_pos, str(val_str))
                    y_pos -= 20
            else:
                c.setFont("Helvetica", 11)
                c.setFillColor(colors.black)
                c.drawString(70, y_pos, str(section_data))
                y_pos -= 20
            
            y_pos -= 10 # Extra space between sections
            
    if "ai_insights" in result and "executive_summary" in result["ai_insights"]:
        if y_pos < 150:
            c.showPage()
            y_pos = height - 50
            
        c.setFont("Helvetica-Bold", 12)
        c.setFillColor(colors.darkslategray)
        c.drawString(50, y_pos, "[AI EXECUTIVE SUMMARY]")
        y_pos -= 20
        
        c.setFont("Helvetica", 11)
        c.setFillColor(colors.black)
        
        # Simple text wrap for the summary
        import textwrap
        text = result["ai_insights"]["executive_summary"]
        wrapped_text = textwrap.wrap(text, width=80)
        for line in wrapped_text:
            if y_pos < 50:
                c.showPage()
                y_pos = height - 50
            c.drawString(70, y_pos, line)
            y_pos -= 15
            
        y_pos -= 15

    c.setFont("Helvetica-Oblique", 10)
    c.setFillColor(colors.gray)
    c.drawString(50, max(y_pos - 30, 30), "Note: Complete interactive dashboard available on the Aura platform.")
    
    c.save()
    return path
