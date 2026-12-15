"""스펠학습: 보이는 입력칸 하나에, 영어가 보이면 뜻을, 한글이 보이면 영어를 넣는다."""
import time

from selenium.webdriver.common.keys import Keys

from utility import CLICK_ERRORS, click_text, first_meaning, normalize, open_stage, step_limit

START_TEXTS = ("스펠 학습 시작", "스펠학습 시작", "학습 시작", "시작하기")
UNKNOWN = "모름"

_INPUT_JS = r"""
const vis = e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);
  return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
const all = [...document.querySelectorAll('input[type="text"], input:not([type]), textarea')]
  .filter(e => vis(e) && !e.disabled && !e.readOnly);
if (!all.length) return null;
return all.includes(document.activeElement) ? document.activeElement : all[0];
"""

# 입력칸 바깥에서 보이는 짧은 글자들 (가장 안쪽 요소만)
_TEXTS_JS = r"""
const out = [];
for (const e of document.body.querySelectorAll('*')) {
  if (['SCRIPT', 'STYLE', 'INPUT', 'TEXTAREA'].includes(e.tagName)) continue;
  if ([...e.children].some(c => (c.innerText || '').trim())) continue;
  const t = (e.innerText || '').trim();
  if (!t || t.length > 120) continue;
  const r = e.getBoundingClientRect();
  if (r.width > 0 && r.height > 0) out.push(t);
}
return out;
"""


def _prompt(driver, words):
    """지금 문제로 보이는 단어를 단어장에서 찾는다. ('en'|'ko', 번호) 또는 None."""
    try:
        texts = driver.execute_script(_TEXTS_JS) or []
    except CLICK_ERRORS:
        return None
    en = {w.lower(): i for i, w in enumerate(words["en"]) if i}
    ko = {normalize(m): i for i, m in enumerate(words["ko"]) if i and m}
    for t in texts:                                  # 1) 영어 단어가 그대로 보임
        if t.lower() in en:
            return "en", en[t.lower()]
    for t in texts:                                  # 2) 뜻 전체가 그대로 보임
        if normalize(t) in ko:
            return "ko", ko[normalize(t)]
    for t in texts:                                  # 3) 뜻 조각이 보임
        n = normalize(t)
        if len(n) < 2:
            continue
        for i in range(1, len(words["en"])):
            if n in words["pieces"][i] or (words["pieces"][i] and all(p in n for p in words["pieces"][i])):
                return "ko", i
    return None


def _input(driver):
    try:
        return driver.execute_script(_INPUT_JS)
    except CLICK_ERRORS:
        return None


def run(driver, main_handle, words):
    """끝난 뒤 '모름'을 넣은 횟수를 돌려준다."""
    if not open_stage(driver, main_handle, "스펠학습", 'a[href*="/Spell/"]'):
        print("못 찾음: 스펠학습 → 스펠 건너뜀")
        return 0
    for text in START_TEXTS:
        if click_text(driver, text, timeout=2):
            time.sleep(1)
            break

    unknown = 0
    idle = 0
    for _ in range(step_limit(words)):
        box = _input(driver)
        if box is None:
            idle += 1
            if idle >= 8:                            # 입력칸이 한참 안 보이면 끝
                break
            time.sleep(0.5)
            continue
        idle = 0
        found = _prompt(driver, words)
        if found is None:
            answer = UNKNOWN
            unknown += 1
        else:
            kind, i = found
            answer = first_meaning(words["ko"][i]) if kind == "en" else words["en"][i]
        try:
            box.clear()
            box.send_keys(answer, Keys.ENTER)
        except CLICK_ERRORS:
            continue
        # 다음 문제로 넘어갈 때까지 기다리고, 안 넘어가면 엔터를 한 번 더 보낸다
        end = time.time() + 2.5
        while time.time() < end and _prompt(driver, words) == found and _input(driver) is not None:
            time.sleep(0.3)
        if found is not None and _prompt(driver, words) == found:
            box2 = _input(driver)
            if box2 is not None:
                try:
                    box2.send_keys(Keys.ENTER)
                except CLICK_ERRORS:
                    pass
            time.sleep(0.8)
    return unknown
