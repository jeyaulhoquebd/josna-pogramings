// book.json → Word ফাইল (.docx)
// চালান: node make_docx.js book.json out.docx
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, HeadingLevel, AlignmentType, Table, TableRow, TableCell,
  WidthType, ShadingType, BorderStyle, PageBreak, Footer, Header, PageNumber, TableOfContents,
  LevelFormat, TabStopType, TabStopPosition,
} = require("docx");

const [, , jsonPath, outPath] = process.argv;
const book = JSON.parse(fs.readFileSync(jsonPath, "utf8"));

const BODY = { ascii: "Segoe UI", hAnsi: "Segoe UI", cs: "Nirmala UI", eastAsia: "Nirmala UI" };
const MONO = { ascii: "Consolas", hAnsi: "Consolas", cs: "Nirmala UI", eastAsia: "Nirmala UI" };
const NAVY = "0D1733", GOLD = "C98A12", SOFT = "5B6475";
const PAGE_W = 8391, PAGE_H = 11906, MARGIN = 850;
const TEXT_W = PAGE_W - 2 * MARGIN; // 6691
const PX_PER_DXA = 96 / 1440;
const COLORS = { k: "A626A4", b: "0B7A8A", f: "2F5AD1", s: "3D8A2F", c: "8A92A3", n: "C25A00" };

function run(text, o = {}) {
  const size = o.size || 19;
  return new TextRun({
    text, font: o.mono ? MONO : (o.font || BODY), size, sizeComplexScript: size,
    bold: o.bold, boldComplexScript: o.bold, italics: o.italics, italicsComplexScript: o.italics,
    color: o.color, shading: o.shade ? { type: ShadingType.CLEAR, color: "auto", fill: o.shade } : undefined,
  });
}

function inl(parts, o = {}) {
  return parts.map(([kind, text, href]) => {
    if (kind === "b") return run(text, { ...o, bold: true });
    if (kind === "i") return run(text, { ...o, italics: true });
    if (kind === "code") return run(text, { ...o, mono: true, size: (o.size || 20) - 2, shade: "EEF0F6", color: "1D2433" });
    if (kind === "link") return run(text, { ...o, color: "2547B8" });
    return run(text, o);
  });
}

const P = (children, o = {}) => new Paragraph({
  children, alignment: o.align || AlignmentType.JUSTIFIED,
  spacing: { after: o.after ?? 80, before: o.before ?? 0, line: o.line ?? 272 },
  ...o.extra,
});

let olInstance = 0;
const noBorder = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };

function boxCell(children, fill, leftColor, width = TEXT_W) {
  return new Table({
    width: { size: width, type: WidthType.DXA }, columnWidths: [width],
    rows: [new TableRow({
      cantSplit: true,
      children: [new TableCell({
        width: { size: width, type: WidthType.DXA },
        shading: { type: ShadingType.CLEAR, color: "auto", fill },
        margins: { top: 90, bottom: 60, left: 160, right: 140 },
        borders: { top: noBorder, bottom: noBorder, right: noBorder, left: { style: BorderStyle.SINGLE, size: 18, color: leftColor } },
        children,
      })],
    })],
  });
}

function codeLines(tokens, plainColor) {
  // টুকরোগুলোকে লাইনে ভাগ
  const lines = [[]];
  for (const [text, kind] of tokens) {
    const pieces = text.split("\n");
    pieces.forEach((piece, i) => {
      if (i > 0) lines.push([]);
      if (piece) lines[lines.length - 1].push([piece, kind]);
    });
  }
  while (lines.length > 1 && lines[lines.length - 1].length === 0) lines.pop();
  return lines.map((ln) => new Paragraph({
    spacing: { after: 0, line: 252 }, keepLines: true, keepNext: true,
    children: ln.length ? ln.map(([t, k]) => run(t.replace(/\t/g, "    "), { mono: true, size: 16, color: COLORS[k] || plainColor, italics: k === "c", bold: k === "k" }))
      : [run(" ", { mono: true, size: 16 })],
  }));
}

function figure(b, chapterLabel) {
  const [w, h] = b.size;
  let dw = Math.min(TEXT_W * PX_PER_DXA, w / (b.png.endsWith(".png") && b.src.endsWith(".svg") ? 2 : 1));
  let dh = dw * h / w;
  const maxH = 330;
  if (dh > maxH) { dh = maxH; dw = dh * w / h; }
  const ext = path.extname(b.png).slice(1).toLowerCase();
  return [
    new Paragraph({
      alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120, after: 60 },
      children: [new ImageRun({ type: ext === "jpg" ? "jpg" : ext, data: fs.readFileSync(b.png), transformation: { width: Math.round(dw), height: Math.round(dh) } })],
    }),
    P([run(`চিত্র ${b.num}: `, { bold: true, size: 16 }), run(b.caption, { size: 16, color: SOFT })], { align: AlignmentType.CENTER, after: 200 }),
  ];
}

const CALLOUT = {
  tip: ["E9F7EF", "2E9D5B", "1F7A45"], warn: ["FFF3E3", "E8890C", "B25F00"], ai: ["EEF1FF", "4C63D9", "3047B8"],
  ex: ["FFFDF6", "E9A92C", "9A6B00"], fact: ["F5EFFF", "8B5CF6", "6D3FD6"], note: ["F3F4F8", "1C2F66", "1C2F66"],
};

function blocks(list) {
  const out = [];
  for (const b of list) {
    switch (b.t) {
      case "p": out.push(P(inl(b.c))); break;
      case "h2": out.push(new Paragraph({ heading: HeadingLevel.HEADING_2, children: inl(b.c, { size: 25, bold: true, color: NAVY }) })); break;
      case "h3": out.push(new Paragraph({ heading: HeadingLevel.HEADING_3, children: inl(b.c, { size: 21, bold: true, color: "2B3A67" }) })); break;
      case "ul": for (const it of b.items) out.push(new Paragraph({ numbering: { reference: "bul", level: 0 }, spacing: { after: 30, line: 268 }, children: inl(it) })); out.push(P([], { after: 40 })); break;
      case "ol": olInstance++; for (const it of b.items) out.push(new Paragraph({ numbering: { reference: "num", level: 0, instance: olInstance }, spacing: { after: 30, line: 268 }, children: inl(it) })); out.push(P([], { after: 40 })); break;
      case "code": {
        const term = ["bash", "powershell", "cmd", "text"].includes(b.lang);
        const head = b.lang === "josna" ? (b.title || "জোছনা কোড") : (b.lang === "text" ? null : "টার্মিনাল");
        const kids = [];
        if (head) kids.push(new Paragraph({ spacing: { after: 40 }, keepNext: true, children: [run("● ", { size: 13, color: "E9A92C" }), run(head, { size: 14, color: term ? "9AA3B7" : "6B7386" })] }));
        kids.push(...codeLines(b.tokens, term ? "E6E9F2" : "1D2433"));
        out.push(boxCell(kids, term ? "141A28" : "F6F7FB", term ? "141A28" : "C9CEDB"));
        if (!(list[list.indexOf(b) + 1] || {}).t || list[list.indexOf(b) + 1].t !== "output") out.push(P([], { after: 60 }));
        break;
      }
      case "output": {
        const kids = [new Paragraph({ spacing: { after: 20 }, keepNext: true, children: [run("ফলাফল", { size: 14, bold: true, color: "9A6B00" })] })];
        if (b.text) kids.push(...codeLines([[b.text, ""]], "1D2433"));
        for (const tb of b.tables) {
          const cw = Math.floor((TEXT_W - 400) / tb.columns.length);
          kids.push(new Table({
            width: { size: cw * tb.columns.length, type: WidthType.DXA }, columnWidths: tb.columns.map(() => cw),
            rows: [tb.columns, ...tb.rows].map((r, ri) => new TableRow({
              children: r.map((c) => new TableCell({
                width: { size: cw, type: WidthType.DXA },
                shading: ri === 0 ? { type: ShadingType.CLEAR, color: "auto", fill: "FBF1D4" } : undefined,
                margins: { left: 80, right: 80, top: 20, bottom: 20 },
                children: [new Paragraph({ spacing: { after: 0 }, children: [run(String(c), { size: 16, bold: ri === 0 })] })],
              })),
            })),
          }));
        }
        if (b.err) kids.push(...codeLines([[b.err, ""]], "C0262D"));
        out.push(boxCell(kids, "FFFDF6", "E9A92C"));
        out.push(P([], { after: 60 }));
        break;
      }
      case "callout": {
        const [fill, edge, labelColor] = CALLOUT[b.kind] || CALLOUT.note;
        const kids = [];
        if (b.label) kids.push(new Paragraph({ spacing: { after: 40 }, children: [run(b.label, { size: 17, bold: true, color: labelColor })] }));
        for (const [kind, parts] of b.items) {
          if (kind === "li") kids.push(new Paragraph({ numbering: { reference: "bul", level: 0 }, spacing: { after: 30, line: 280 }, children: inl(parts, { size: 19 }) }));
          else kids.push(P(inl(parts, { size: 19 }), { after: 60, line: 280 }));
        }
        out.push(boxCell(kids, fill, edge));
        out.push(P([], { after: 60 }));
        break;
      }
      case "table": {
        const n = b.rows[0].length;
        const cw = Math.floor(TEXT_W / n);
        out.push(new Table({
          width: { size: cw * n, type: WidthType.DXA }, columnWidths: Array(n).fill(cw),
          rows: b.rows.map((r, ri) => new TableRow({
            tableHeader: ri === 0, cantSplit: true,
            children: r.map((c) => new TableCell({
              width: { size: cw, type: WidthType.DXA },
              shading: { type: ShadingType.CLEAR, color: "auto", fill: ri === 0 ? NAVY : (ri % 2 ? "FFFFFF" : "F8F9FC") },
              margins: { left: 100, right: 100, top: 40, bottom: 40 },
              borders: { top: noBorder, left: noBorder, right: noBorder, bottom: { style: BorderStyle.SINGLE, size: 4, color: "E3E6EE" } },
              children: [new Paragraph({ spacing: { after: 0, line: 260 }, children: inl(c, { size: 17, bold: ri === 0, color: ri === 0 ? "FFFFFF" : undefined }) })],
            })),
          })),
        }));
        out.push(P([], { after: 60 }));
        break;
      }
      case "figure": out.push(...figure(b)); break;
      case "pagebreak": out.push(new Paragraph({ children: [new PageBreak()] })); break;
    }
  }
  return out;
}

const BN = (n) => String(n).replace(/[0-9]/g, (d) => "০১২৩৪৫৬৭৮৯"[d]);
const body = [];
// শিরোনাম পাতা
body.push(
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 1800, after: 200 }, children: [new ImageRun({ type: "png", data: fs.readFileSync(book.logo), transformation: { width: 90, height: 90 } })] }),
  P([run(book.title, { size: 40, color: NAVY, bold: true })], { align: AlignmentType.CENTER, after: 120, line: 400 }),
  P([run(book.subtitle, { size: 19, color: SOFT })], { align: AlignmentType.CENTER, after: 900 }),
  P([run(book.author, { size: 24, bold: true })], { align: AlignmentType.CENTER }),
  new Paragraph({ children: [new PageBreak()] }),
);
// কপিরাইট
const copy = [
  [book.title, true], ["লেখক: " + book.author], ["প্রথম প্রকাশ: নভেম্বর ২০২৬"],
  ["স্বত্ব © ২০২৬ " + book.author + "। সর্বস্বত্ব সংরক্ষিত।"],
  ["বইটি শুধু জোছনার ওয়েবসাইট (" + book.website + ") থেকে অনলাইনে বিনামূল্যে পড়া যাবে। লেখকের লিখিত অনুমতি ছাড়া বইটির কোনো অংশ ডাউনলোড, কপি, ছাপা, বিক্রি বা অন্য কোথাও প্রকাশ করা যাবে না।"],
  ["জোছনা একটি মুক্ত সফটওয়্যার (MIT লাইসেন্স)। বইয়ের সব উদাহরণ জোছনা ০.৭.১ এ চালিয়ে পরীক্ষা করা, আর প্রতিটি \"ফলাফল\" আসল চালানোর ফল।"],
  ["জোছনার ওয়েবসাইট: " + book.website], ["লেখকের ইমেইল: " + book.email],
];
copy.forEach(([t, b], i) => body.push(P([run(t, { size: 16, color: SOFT, bold: b })], { align: AlignmentType.LEFT, before: i === 0 ? 6200 : 0, after: 80, line: 260 })));
body.push(new Paragraph({ children: [new PageBreak()] }));
// সূচিপত্র
body.push(P([run("সূচিপত্র", { size: 36, color: NAVY, bold: true })], { align: AlignmentType.LEFT, after: 200 }));
body.push(new TableOfContents("সূচিপত্র", { hyperlink: true, headingStyleRange: "1-1" }));

let part = 0;
for (const it of book.items) {
  if (it.t === "part") {
    body.push(
      new Paragraph({ pageBreakBefore: true, spacing: { before: 3600, after: 160 }, children: [run(book.parts[part] + " খণ্ড", { size: 20, bold: true, color: GOLD })] }),
      new Paragraph({ heading: HeadingLevel.HEADING_1, spacing: { after: 200 }, children: [run(book.parts[part] + " খণ্ড: " + it.title, { size: 44, bold: true, color: NAVY })] }),
      P([run(it.desc, { size: 22, color: SOFT })], { align: AlignmentType.LEFT, after: 200 }),
    );
    if (it.intro) body.push(P([run(it.intro, { size: 18, color: SOFT })], { align: AlignmentType.LEFT }));
    part++;
    continue;
  }
  if (it.num) body.push(new Paragraph({ pageBreakBefore: true, keepNext: true, spacing: { after: 40 }, children: [run("অধ্যায় " + BN(it.num), { size: 17, bold: true, color: GOLD })] }));
  body.push(new Paragraph({
    heading: HeadingLevel.HEADING_1, pageBreakBefore: !it.num && !(it.title.startsWith("পরিশিষ্ট") && !it.title.startsWith("পরিশিষ্ট ক")),
    border: { bottom: { style: BorderStyle.SINGLE, size: 12, color: "E9A92C", space: 6 } },
    children: [run((it.num ? BN(it.num) + ". " : "") + it.title, { size: 36, bold: true, color: NAVY })],
  }));
  body.push(...blocks(it.blocks));
}
// পিছনের পাতা
body.push(
  new Paragraph({ pageBreakBefore: true, spacing: { before: 2400, after: 300 }, children: [run("\"নিজের ভাষায় চিন্তা করা যায় সবচেয়ে গভীরভাবে। জোছনা সেই ভাষায় কম্পিউটারের সাথে কথা বলার সুযোগ দেয়।\"", { size: 28, color: NAVY, bold: true })] }),
  P([run("এই বইয়ে আছে প্রোগ্রামিংয়ের একেবারে প্রথম ধাপ থেকে শুরু করে ডেটা বিশ্লেষণ, মেশিন লার্নিং, নিউরাল নেটওয়ার্ক আর চ্যাটবট পর্যন্ত — সব বাংলায়, সব উদাহরণ চালিয়ে দেখা।", { size: 20, color: SOFT })], { after: 600 }),
  new Paragraph({ children: [new ImageRun({ type: "png", data: fs.readFileSync(book.logo), transformation: { width: 64, height: 64 } })] }),
  P([run(book.website, { size: 18, color: GOLD, bold: true })], { align: AlignmentType.LEFT, after: 0 }),
  P([run(book.email, { size: 18, color: GOLD, bold: true })], { align: AlignmentType.LEFT }),
);

const coverSize = { width: Math.round(PAGE_W * PX_PER_DXA), height: Math.round(PAGE_H * PX_PER_DXA) };
const doc = new Document({
  creator: book.author, title: book.title, description: book.subtitle,
  features: { updateFields: true },
  styles: {
    default: { document: { run: { font: BODY, size: 19, sizeComplexScript: 19 }, paragraph: { spacing: { line: 272 } } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: BODY, size: 36, bold: true, color: NAVY }, paragraph: { spacing: { before: 120, after: 280 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: BODY, size: 25, bold: true, color: NAVY }, paragraph: { spacing: { before: 280, after: 80 }, keepNext: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true, run: { font: BODY, size: 21, bold: true, color: "2B3A67" }, paragraph: { spacing: { before: 200, after: 60 }, keepNext: true, outlineLevel: 2 } },
      { id: "TOC1", name: "toc 1", basedOn: "Normal", next: "Normal", run: { font: BODY, size: 18 }, paragraph: { spacing: { after: 40 } } },
    ],
  },
  numbering: {
    config: [
      { reference: "bul", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 360, hanging: 240 } }, run: { color: "E9A92C" } } }] },
      { reference: "num", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 400, hanging: 300 } }, run: { bold: true, color: "1C2F66" } } }] },
    ],
  },
  sections: [
    {
      properties: { page: { size: { width: PAGE_W, height: PAGE_H }, margin: { top: 0, bottom: 0, left: 0, right: 0, header: 0, footer: 0 } } },
      children: [new Paragraph({ spacing: { after: 0, line: 240 }, children: [new ImageRun({ type: "png", data: fs.readFileSync(book.cover), transformation: coverSize, floating: { horizontalPosition: { offset: 0 }, verticalPosition: { offset: 0 }, behindDocument: true } })] })],
    },
    {
      properties: { page: { size: { width: PAGE_W, height: PAGE_H }, margin: { top: 960, bottom: 960, left: MARGIN, right: MARGIN, header: 450, footer: 450 }, pageNumbers: { start: 2 } } },
      headers: { default: new Header({ children: [P([run(book.title, { size: 14, color: "9AA1B0" })], { align: AlignmentType.CENTER, after: 0 })] }) },
      footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ children: [PageNumber.CURRENT], font: BODY, size: 17, color: SOFT })] })] }) },
      children: body,
    },
  ],
});

Packer.toBuffer(doc).then((buf) => fs.writeFileSync(outPath, buf));
