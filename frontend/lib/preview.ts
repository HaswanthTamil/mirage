import type { ChallengeDomain } from "./api/types";

const escapeXml = (value: string) =>
  value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");

const numeric = (value: unknown, fallback: number) => {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : fallback;
};

function shapeMarkup(
  shape: string,
  x: number,
  y: number,
  size: number,
  fill: string,
  rotation = 0,
) {
  const half = size / 2;
  if (shape === "circle")
    return `<circle cx="${x}" cy="${y}" r="${half}" fill="${fill}"/>`;
  if (shape === "triangle")
    return `<path d="M${x} ${y - half}L${x + half} ${y + half}H${x - half}Z" fill="${fill}" transform="rotate(${rotation} ${x} ${y})"/>`;
  if (shape === "rectangle")
    return `<rect x="${x - half}" y="${y - half * 0.65}" width="${size}" height="${size * 0.65}" fill="${fill}" transform="rotate(${rotation} ${x} ${y})"/>`;
  return `<rect x="${x - half}" y="${y - half}" width="${size}" height="${size}" fill="${fill}" transform="rotate(${rotation} ${x} ${y})"/>`;
}

export function buildPreviewSvg(
  domain: ChallengeDomain,
  data: Record<string, unknown>,
  prompt: string,
) {
  const heading = escapeXml(String(data.title ?? "Visual challenge"));
  const colors = ["#c06445", "#527c74", "#d2a84d", "#71849d"];
  let artwork = "";

  if (domain === "chart_reasoning") {
    const chartType = String(data.chart_type ?? "bar");
    const categories = String(data.categories ?? "A, B, C, D")
      .split(",")
      .map((item) => item.trim())
      .filter(Boolean)
      .slice(0, 6);
    const values = String(data.values ?? "38, 72, 54, 91")
      .split(",")
      .map((item) => Number(item.trim()) || 0)
      .slice(0, 6);
    const max = Math.max(1, ...values);
    const points = categories.map((category, index) => ({
      category,
      value: values[index] ?? 10,
      x: 170 + index * (660 / Math.max(1, categories.length - 1)),
      y: 640 - Math.round(((values[index] ?? 10) / max) * 340),
    }));
    if (chartType === "pie") {
      const total = Math.max(
        1,
        values.reduce((sum, value) => sum + Math.max(0, value), 0),
      );
      let angle = -Math.PI / 2;
      artwork = points
        .map((point, index) => {
          const nextAngle =
            angle + (Math.max(0, point.value) / total) * Math.PI * 2;
          const x1 = 510 + 195 * Math.cos(angle);
          const y1 = 465 + 195 * Math.sin(angle);
          const x2 = 510 + 195 * Math.cos(nextAngle);
          const y2 = 465 + 195 * Math.sin(nextAngle);
          const large = nextAngle - angle > Math.PI ? 1 : 0;
          const path = `<path d="M510 465L${x1} ${y1}A195 195 0 ${large} 1 ${x2} ${y2}Z" fill="${colors[index % colors.length]}"/>`;
          const legend = `<text x="760" y="${330 + index * 54}" font-size="22" fill="#59635f">${escapeXml(point.category)} · ${point.value}</text>`;
          angle = nextAngle;
          return path + legend;
        })
        .join("");
    } else if (chartType === "line" || chartType === "scatter") {
      const dots = points
        .map(
          (point, index) =>
            `<circle cx="${point.x}" cy="${point.y}" r="10" fill="${colors[index % colors.length]}"/><text x="${point.x}" y="690" text-anchor="middle" font-size="22" fill="#59635f">${escapeXml(point.category)}</text>`,
        )
        .join("");
      const line =
        chartType === "line"
          ? `<polyline points="${points.map((point) => `${point.x},${point.y}`).join(" ")}" fill="none" stroke="#527c74" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/>`
          : "";
      artwork = `${line}${dots}<path d="M120 640H900M120 640V240" stroke="#59635f" stroke-width="3" fill="none"/>`;
    } else {
      artwork =
        points
          .map((point, index) => {
            const height = Math.round((point.value / max) * 340);
            const width = Math.min(108, 500 / points.length);
            return `<rect x="${point.x - width / 2}" y="${640 - height}" width="${width}" height="${height}" rx="4" fill="${colors[index % colors.length]}"/><text x="${point.x}" y="690" text-anchor="middle" font-size="22" fill="#59635f">${escapeXml(point.category)}</text>`;
          })
          .join("") +
        `<path d="M120 640H900M120 640V240" stroke="#59635f" stroke-width="3" fill="none"/>`;
    }
    if (chartType !== "pie")
      artwork += `<text x="510" y="760" text-anchor="middle" font-size="20" fill="#59635f">${escapeXml(String(data.x_label ?? "Category"))}</text><text x="82" y="440" text-anchor="middle" font-size="20" fill="#59635f" transform="rotate(-90 82 440)">${escapeXml(String(data.y_label ?? "Value"))}</text>`;
  } else if (domain === "ocr") {
    const text = escapeXml(String(data.text ?? "NORTH / 284 / EAST"));
    const fontSize = Math.min(78, Math.max(22, numeric(data.font_size, 46)));
    const rotation = Math.max(-35, Math.min(35, numeric(data.rotation, 0)));
    const spacing = Math.max(0, Math.min(24, numeric(data.spacing, 8)));
    const noise = Math.max(0, Math.min(10, numeric(data.noise_level, 0)));
    const noiseMarks = Array.from(
      { length: Math.round(noise * 2) },
      (_, index) =>
        `<circle cx="${190 + ((index * 83) % 650)}" cy="${328 + ((index * 47) % 220)}" r="${2 + (index % 3)}" fill="#817d73" opacity=".24"/>`,
    ).join("");
    artwork = `<rect x="135" y="300" width="750" height="280" rx="8" fill="#e6e3d8" stroke="#b6b3a8" stroke-width="3"/>${noiseMarks}<text x="510" y="455" text-anchor="middle" font-size="${fontSize}" font-weight="600" letter-spacing="${spacing}" fill="#28302e" transform="rotate(${rotation} 510 455)">${text}</text><path d="M165 610H860" stroke="#d7d4ca" stroke-width="5"/>`;
  } else if (domain === "object_recognition") {
    const shapes = String(data.objects ?? "circle, square, triangle")
      .split(",")
      .map((shape) => shape.trim().toLowerCase())
      .filter(Boolean)
      .slice(0, 6);
    const palette: Record<string, string> = {
      oxide: colors[0],
      sage: colors[1],
      ochre: colors[2],
      blue: colors[3],
    };
    const fill = palette[String(data.color ?? "oxide")] ?? colors[0];
    const size = Math.max(48, Math.min(150, numeric(data.size, 92)));
    const scattered = String(data.position ?? "").includes("scattered");
    const objectRotation = Math.max(
      -180,
      Math.min(180, numeric(data.rotation, 0)),
    );
    artwork = shapes
      .map((shape, index) => {
        const x = scattered ? 280 + (index % 3) * 220 : 240 + index * 190;
        const y = scattered ? 360 + Math.floor(index / 3) * 220 : 470;
        return shapeMarkup(
          shape,
          x,
          y,
          size,
          colors[(index + colors.indexOf(fill)) % colors.length],
          objectRotation,
        );
      })
      .join("");
  } else if (domain === "spatial_reasoning") {
    const containment = String(data.containment ?? "inside");
    const overlap = String(data.overlap ?? "none");
    const rotation = String(data.orientation ?? "upright").includes("left")
      ? -35
      : String(data.orientation ?? "").includes("right")
        ? 35
        : 0;
    const triangleX = containment === "outside" ? 850 : 610;
    const circleX = overlap === "partial" ? 280 : 390;
    artwork = `<rect x="230" y="270" width="560" height="420" fill="none" stroke="#28302e" stroke-width="8"/>${shapeMarkup("circle", circleX, 470, 120, colors[0])}${shapeMarkup("triangle", triangleX, 485, 150, colors[1], rotation)}<text x="510" y="735" text-anchor="middle" font-size="20" fill="#59635f">${escapeXml(String(data.relationship ?? "Relative position"))}</text>`;
  } else {
    const sequence = String(data.sequence ?? "Circle, Square, Circle, ?")
      .split(",")
      .map((item) => item.trim().toLowerCase())
      .slice(0, 9);
    const columns = String(data.grid ?? "1 × 5").startsWith("3")
      ? 3
      : sequence.length > 5
        ? 3
        : sequence.length;
    const rotation = numeric(String(data.rotation ?? "0").replace("°", ""), 0);
    artwork = sequence
      .map((item, index) => {
        const x =
          columns === 1 ? 180 + index * 165 : 250 + (index % columns) * 260;
        const y = columns === 1 ? 470 : 360 + Math.floor(index / columns) * 230;
        if (item === "?" || item.includes("missing"))
          return `<text x="${x}" y="${y + 22}" text-anchor="middle" font-size="74" fill="#28302e">?</text>`;
        const shape = item.includes("triangle")
          ? "triangle"
          : item.includes("square")
            ? "square"
            : "circle";
        return shapeMarkup(
          shape,
          x,
          y,
          92,
          colors[index % colors.length],
          rotation * index,
        );
      })
      .join("");
  }

  const titleY = 130;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024"><rect width="1024" height="1024" fill="#f5f4ef"/><text x="120" y="${titleY}" font-family="sans-serif" font-size="38" font-weight="600" fill="#28302e">${heading}</text><text x="120" y="190" font-family="sans-serif" font-size="19" fill="#7a807a">${escapeXml(domain.replaceAll("_", " ").toUpperCase())}</text>${artwork}<path d="M120 820H904" stroke="#dedbd2" stroke-width="2"/><text x="120" y="870" font-family="sans-serif" font-size="20" fill="#59635f">${escapeXml(prompt || "Question preview")}</text></svg>`;
}
