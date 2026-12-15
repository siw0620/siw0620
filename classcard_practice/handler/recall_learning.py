"""리콜학습 (/Recall/): 위의 영어 단어를 보고 1~4번 중 단어장 뜻과 맞는 줄을 고른다."""
import re
import time

from utility import (
    CLICK_ERRORS,
    body_text,
    click_element,
    meaning_score,
    open_stage,
    press,
    step_limit,
)

_WORD_JS = r"""
const want = new Set(arguments[0]);
let best = null, top = 1e9;
for (const e of document.body.querySelectorAll('*')) {
  const t = (e.innerText || '').trim().toLowerCase();
  if (!t || !want.has(t)) continue;
  const r = e.getBoundingClientRect();
  if (r.width <= 0 || r.height <= 0) continue;
  if (r.top < top) { top = r.top; best = t; }
}
return best;
"""

# 숫자 1~4로 시작하고 다른 번호 줄을 품지 않는 가장 큰 요소 = 그 번호의 줄
_ROWS_JS = r"""
const word = (arguments[0] || '').toLowerCase();
const rows = {};
for (const e of document.body.querySelectorAll('*')) {
  const t = (e.innerText || '').trim();
  if (!t || t.length > 300) continue;
  const m = t.match(/^([1-4])[\s.)]*([^\s/][\s\S]*)$/);
  if (!m) continue;
  if (/\n\s*[1-4][\s.)]/.test(t)) continue;
  if (word && t.toLowerCase().includes(word)) continue;
  const r = e.getBoundingClientRect();
  if (r.width <= 0 || r.height <= 0) continue;
  const area = r.width * r.height;
  if (!rows[m[1]] || area > rows[m[1]].area) rows[m[1]] = {el: e, area: area, text: m[2]};
}
return Object.keys(rows).sort().map(k => [Number(k), rows[k].el, rows[k].text]);
"""

_NEED_RE = re.compile(r"뜻\s*(\d+)\s*개")


def _current_word(driver, en_lower):
    try:
        return driver.execute_script(_WORD_JS, en_lower)
    except CLICK_ERRORS:
        return None


def _rows(driver, word):
    try:
        return {d: (el, text) for d, el, text in (driver.execute_script(_ROWS_JS, word) or [])}
    except CLICK_ERRORS:
        return {}


def _need(driver):
    """'다의어입니다. 뜻 N개를 선택하세요.'가 있으면 N, 없으면 1."""
    m = _NEED_RE.search(body_text(driver))
    return int(m.group(1)) if m else 1


def _snapshot(driver, el):
    try:
        return driver.execute_script("return arguments[0].outerHTML;", el)
    except CLICK_ERRORS:
        return None


def _choose(driver, d, el, word, en_lower):
    """숫자 키를 먼저 보내고, 반응이 없으면 그 줄을 클릭한다."""
    before = _snapshot(driver, el)
    press(driver, str(d))
    time.sleep(0.35)
    after = _snapshot(driver, el)
    if after is None or after != before or _current_word(driver, en_lower) != word:
        return
    click_element(driver, el)
    time.sleep(0.35)


def _rank(rows, idx, words):
    if not idx:
        return sorted(rows)
    pieces, meaning = words["pieces"][idx], words["ko"][idx]
    scored = [(meaning_score(pieces, meaning, text.replace("정답", "")), d) for d, (_, text) in rows.items()]
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [d for _, d in scored]


def run(driver, main_handle, words):
    if not open_stage(driver, main_handle, "리콜학습", 'a[href*="/Recall/"]'):
        print("못 찾음: 리콜학습 → 리콜 건너뜀")
        return
    en_lower = [w.lower() for w in words["en"][1:]]
    index = {w: i + 1 for i, w in enumerate(en_lower)}
    limit = step_limit(words)
    idle = 0
    for _ in range(limit):
        word = _current_word(driver, en_lower) if en_lower else None
        rows = _rows(driver, word)
        if not rows:
            idle += 1
            if idle >= 8:                          # 보기 줄이 한참 안 보이면 끝
                break
            time.sleep(0.5)
            continue
        idle = 0
        need = _need(driver)
        ranked = _rank(rows, index.get(word), words)
        clicked, correct, tries = set(), 0, 0
        while correct < need and tries < need + 1:
            # 틀린 뒤에는 초록 '정답' 줄을 우선 누른다
            green = [d for d, (_, t) in rows.items() if "정답" in t and d not in clicked]
            todo = green or [d for d in ranked if d not in clicked and d in rows]
            if not todo:
                break
            d = todo[0]
            _choose(driver, d, rows[d][0], word, en_lower)
            clicked.add(d)
            tries += 1
            if word and _current_word(driver, en_lower) != word:
                break                              # 카드가 넘어감
            rows = _rows(driver, word)
            if d in rows and "정답" in rows[d][1]:  # 고른 줄이 초록 '정답'이면 맞음, 빨강이면 틀림
                correct += 1
        # 마지막 클릭 뒤에만 단어가 바뀌는지 확인한다
        end = time.time() + 3
        while word and time.time() < end and _current_word(driver, en_lower) == word:
            time.sleep(0.3)
