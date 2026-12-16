import { jsPDF } from "jspdf";
import autoTable from "jspdf-autotable";
import { DECISION } from "./theme";

/** Audit-ready PDF of a single investigation (what a T&S team attaches to a seller ticket). */
export function exportInvestigationPdf(inv) {
  const r = inv.report || {};
  const doc = new jsPDF({ unit: "pt", format: "a4" });
  const x = 40;
  let y = 48;

  doc.setFont("helvetica", "bold").setFontSize(18).text("TrustLens AI · Investigation Report", x, y);
  y += 20;
  doc.setFont("helvetica", "normal").setFontSize(10).setTextColor(100)
    .text(`Case #${inv.id} · ${new Date(inv.created_at).toLocaleString()} · engine: ${inv.engine}`, x, y);
  doc.setTextColor(0);
  y += 22;

  autoTable(doc, {
    startY: y, theme: "grid", styles: { fontSize: 10 }, headStyles: { fillColor: [59, 63, 216] },
    head: [["Listing", "Decision", "Risk", "Severity", "Confidence"]],
    body: [[inv.title, DECISION[inv.decision]?.label || inv.decision, inv.risk_score, inv.severity, `${inv.confidence}%`]],
  });
  y = doc.lastAutoTable.finalY + 20;

  const para = (title, text) => {
    if (!text) return;
    doc.setFont("helvetica", "bold").setFontSize(12).text(title, x, y);
    y += 14;
    const lines = doc.setFont("helvetica", "normal").setFontSize(10).splitTextToSize(text, 515);
    doc.text(lines, x, y);
    y += lines.length * 12 + 12;
  };
  para("Summary", r.summary);
  para("Routing", r.risk?.routing_reason);
  para("Seller guidance", r.seller_guidance);

  if (r.violated_policies?.length) {
    autoTable(doc, {
      startY: y, styles: { fontSize: 9 }, headStyles: { fillColor: [198, 40, 57] },
      head: [["Policy", "Severity", "Evidence", "Reason"]],
      body: r.violated_policies.map((v) => [`${v.code} ${v.title}`, v.severity || "", v.evidence, v.reason]),
    });
    y = doc.lastAutoTable.finalY + 16;
  }
  if (r.risk?.factors?.length) {
    autoTable(doc, {
      startY: y, styles: { fontSize: 9 }, headStyles: { fillColor: [80, 80, 100] },
      head: [["Risk factor", "Points"]], body: r.risk.factors.map((f) => [f.factor, f.points]),
    });
    y = doc.lastAutoTable.finalY + 16;
  }
  if (inv.reviews?.length) {
    autoTable(doc, {
      startY: y, styles: { fontSize: 9 }, headStyles: { fillColor: [15, 118, 110] },
      head: [["Reviewer", "Decision", "Note", "When"]],
      body: inv.reviews.map((rv) => [rv.reviewer_name, rv.decision, rv.note, new Date(rv.created_at).toLocaleString()]),
    });
  }
  doc.save(`trustlens-case-${inv.id}.pdf`);
}
