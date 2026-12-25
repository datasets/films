// Turns Wikipedia article source into plain text, by section.

const KEEP = [
  [/^(plot|synopsis|premise|story|summary|plot summary)$/i, "p"],
  [/^(reception|critical (reception|response|reaction|assessment)|reviews|themes|style|analysis|interpretation)/i, "r"],
];

// Things that would confuse the search for headings, or that hold no prose.
const strip = (s) => s
  .replace(/<!--[\s\S]*?-->/g, "").replace(/<ref[^>]*\/>/gi, "").replace(/<ref[\s\S]*?<\/ref>/gi, "")
  .replace(/<gallery[\s\S]*?<\/gallery>/gi, "").replace(/^=.*$/gm, (line) => line.replace(/<[^>]+>|\{\{[^{}]*\}\}/g, ""));

// Templates whose text is part of the sentence, such as a Japanese title: keep the readable part.
const keepText = (s) => s
  .replace(/\{\{\s*(?:nihongo\d?|nihongo foot|ill|interlanguage link|nowrap|nobr|em|strong|abbr|sic)\s*\|\s*([^{}|]*)[^{}]*\}\}/gi, "$1")
  .replace(/\{\{\s*(?:transliteration|transl)\s*\|[^{}|]*\|\s*(?:[a-z]+\|)?([^{}|]*)[^{}]*\}\}/gi, "$1")
  .replace(/\{\{\s*(?:lang|langx|lang-[a-z]+)\s*\|(?:[^{}|]*\|)?\s*([^{}|=]*)(?:\|[^{}]*)?\}\}/gi, "$1")
  .replace(/\{\{\s*(RMS|HMS|USS|SS|MV|MS)\s*\|\s*([^{}|]*)[^{}]*\}\}/g, "$1 $2").replace(/\{\{\s*ship\s*\|\s*([^{}|]*)\|\s*([^{}|]*)[^{}]*\}\}/gi, (_, kind, name) => (/^[A-Z]{2,4}$/.test(kind.trim()) ? `${kind.trim()} ${name}` : name)) // "German battleship" is usually already said
  .replace(/\{\{\s*(?:'|apos)\s*\}\}/g, "'").replace(/\{\{\s*(?:snd|spnd|spaced ndash|ndash|mdash)\s*\}\}/gi, " – ");

function clean(s) {
  for (let i = 0; i < 8; i++) {
    const t = keepText(s).replace(/\{\{[^{}]*\}\}/g, " ").replace(/\{\|[^{}]*?\|\}/g, " ");
    if (t === s) break;
    s = t;
  }
  return s
    .replace(/\[\[(?!(?:File|Image|Category):)(?:[^|\[\]]*\|)?([^\[\]]*)\]\]/gi, "$1") // links first: captions contain them
    .replace(/\[\[(?:File|Image|Category):[^\[\]]*\]\]/gi, " ").replace(/^\s*(?:File|Image):.*$/gim, " ").replace(/\[https?:\S+ ?([^\]]*)\]/g, "$1")
    .replace(/<[^>]+>/g, " ").replace(/'{2,}/g, "").replace(/&[a-z]+;/g, " ").replace(/\[\[|\]\]/g, "");
}

/** Split an article into its lead, plot and reception text. */
export function sections(wikitext) {
  const parts = strip(wikitext).split(/^(={2,4})\s*(.*?)\s*\1\s*$/m);
  const out = { l: clean(parts[0]), p: "", r: "" };
  let kind = null;
  for (let i = 1; i < parts.length; i += 3) {
    const hit = KEEP.find(([re]) => re.test(parts[i + 1]));
    if (hit && (hit[1] !== "p" || parts[i].length === 2)) kind = hit[1]; // "Story" under Production is not the plot
    else if (parts[i].length === 2) kind = null; // subsections stay with their parent section
    if (kind) out[kind] += " " + clean(parts[i + 2]);
  }
  return out;
}

const LONGEST = 330;

/** One or two sentences on what happens: from the introduction if it says, otherwise the start of the plot. */
export function opening(l, p) {
  const flat = (s) => s.replace(/\s+/g, " ").replace(/ ?\( *[;,]? *\)/g, "").replace(/ ([,.;:])/g, "$1").trim();
  const cut = (s) => flat(s).replace(/\b(Mr|Mrs|Ms|Dr|St|Jr|Sr|vs|Lt|Col|Gen|Sgt|Capt|Prof|No|[A-Z])\.(["”]?) /g, "$1.$2\u0000").split(/(?<=[.!?]["'”’]?) (?=["'“‘A-Z0-9])/).map((x) => x.replaceAll("\u0000", " "));
  const lead = cut(l).slice(1), plot = cut(p);
  // Sentences about the making, the reception or the ending are no use here.
  const off = /\b(box office|gross(ed|ing)|sequel|remake|follow-up|premiered|reviews|festival|nominat\w+|Academy|awards?|critics|soundtrack|budget|released|screenplay|filming|principal photography|cameo|ending with)\b/i;
  const says = [
    /\b(follows?|tells? (the|a) (\w+ )?(story|tale)|tells of|cent(er|re)s (on|around)|revolves? around|is about|plot (concerns|involves)|story (of|concerns)|depicts|chronicles|concerns|focuse?s on)\b/i,
    /^(In|Set in) (the film|the story|it)\b|^Set (in|during|on)\b/, // "In the film, a man ..."
    /\b(as|plays?|portrays?) [^.]*?\b(an?|the|two|three) [^.]*?\b(who|whose|as (he|she|they))\b/, // "stars X as Y, a boy who ..."
  ];
  let pick = "";
  for (const re of says) pick ||= lead.find((s) => re.test(s) && !off.test(s) && s.length > 60 && s.length <= LONGEST) ?? "";
  if (!pick) for (const s of plot.slice(0, 3)) {
    if (pick && (pick.length > 150 || pick.length + s.length >= LONGEST)) break;
    pick += (pick && " ") + s;
  }
  if (pick.length < 40) pick = lead.find((s) => says[0].test(s)) ?? plot[0] ?? "";
  if (pick.length < 40) pick = cut(l).slice(0, 2).join(" ");
  return pick.length > LONGEST ? pick.slice(0, LONGEST - 10).replace(/[\s,;:]+\S*$/, "") + "…" : pick;
}
