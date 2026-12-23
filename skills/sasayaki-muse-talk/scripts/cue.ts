// Only return fixed words. The user transcript must never enter the shell command.
function sasayakiCue(input: string): string {
  const line = input.normalize("NFKC").replace(/[\s、。,.!?！？〜～]/g, "");
  if (/(?:囁|ささや)(?:かないで|くのを?やめ|き(?:声)?(?:は|を)?(?:なし|やめ|オフ)|いてほしくない)|(?:普通|いつも|普段|元)の声|声を戻して/.test(line)) return "plain";
  if (/そのまま|動かないで|やめて|しないで/.test(line)) return "hold";
  if (/^(?:正面|真ん中|いつもの距離|元の位置)(?:に|へ)?(?:戻って|戻して|お願い|来て)$/.test(line)) return "front";
  if (/^もう(?:一回|一度|1回|1度|いっかい)(?:お願い|言って)?$/.test(line)) return "repeat";
  const m = /^(?:じゃあ|次は|今度は|もう一度)?(左|右|反対|逆)(?:側)?(?:の)?(?:お?耳(?:元|もと)?)?(?:に|へ|で|から)?(?:も)?(?:もう一回|もう一度)?(?:おやすみって|そっと|優しく)?(?:来て|きて|お願い|言って|話して|囁いて|ささやいて)(?:ね|ください|くれる|ほしい)?$/.exec(line);
  if (m) return m[1] === "右" ? "right" : m[1] === "左" ? "left" : "other";
  if (/^(?:もう一度|そっと|優しく|小さな声で|小声で|耳元で|おやすみって)*(?:囁いて|ささやいて)(?:ね|ください|くれる|ほしい)?$/.test(line)) return "whisper";
  // Keep contact separate from automatic whispered speech. Pass no transcript.
  if (/(?<!テ)キス|口づけ|くちづけ|ちゅっ|チュッ|kiss|💋/i.test(line)) return "hold";
  return "auto";
}
