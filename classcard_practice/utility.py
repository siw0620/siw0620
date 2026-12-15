"""공통 도구: 화면 지우기, 설정 읽기, 글자로 요소 찾기/누르기, 탭 정리, 단어장 읽기."""
import json
import os
import re
import time

from selenium.common.exceptions import (
    ElementClickInterceptedException,
    ElementNotInteractableException,
    JavascriptException,
    NoSuchElementException,
    StaleElementReferenceException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

BASE_URL = "https://www.classcard.net"
HERE = os.path.dirname(os.path.abspath(__file__))

# 이 예외들은 "그 클릭 한 번이 실패했다"로만 보고 다음 방법으로 넘어간다.
CLICK_ERRORS = (
    StaleElementReferenceException,
    TimeoutException,
    NoSuchElementException,
    ElementClickInterceptedException,
    ElementNotInteractableException,
    JavascriptException,
)


# ---------------------------------------------------------------- 화면 / 설정
def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")


def load_config():
    """config.json을 읽는다. 내용은 절대 출력하지 않는다."""
    path = os.path.join(HERE, "config.json")
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


# ---------------------------------------------------------------- 글자로 찾기
_FIND_JS = r"""
const want = arguments[0].replace(/\s+/g, '');
const exact = arguments[1];
const vis = e => {
  const r = e.getBoundingClientRect();
  if (r.width <= 0 || r.height <= 0) return false;
  const s = getComputedStyle(e);
  return s.visibility !== 'hidden' && s.display !== 'none' && parseFloat(s.opacity || '1') > 0;
};
const txt = e => (e.innerText || '').replace(/\s+/g, '');
let hits = [];
for (const e of document.body.querySelectorAll('*')) {
  if (['SCRIPT', 'STYLE', 'NOSCRIPT'].includes(e.tagName)) continue;
  const t = txt(e);
  if (!t || (exact ? t !== want : !t.includes(want))) continue;
  if (vis(e)) hits.push(e);
}
const set = new Set(hits);
hits = hits.filter(e => ![...e.children].some(c => set.has(c)));   // 가장 안쪽 요소만
hits.sort((a, b) => (txt(a) === want ? 0 : 1) - (txt(b) === want ? 0 : 1) || txt(a).length - txt(b).length);
return hits.map(e => e.closest('a,button,[role="button"],[onclick],label') || e);
"""


def find_text(driver, text, exact=False, timeout=0.0):
    """화면에 보이는 글자로 요소를 찾는다(공백 무시). 없으면 빈 리스트."""
    end = time.time() + timeout
    while True:
        try:
            found = driver.execute_script(_FIND_JS, text, exact) or []
        except CLICK_ERRORS:
            found = []
        if found or time.time() >= end:
            return found
        time.sleep(0.3)


def text_visible(driver, text):
    return bool(find_text(driver, text))


def click_element(driver, el):
    try:
        el.click()
        return True
    except CLICK_ERRORS:
        pass
    try:
        driver.execute_script("arguments[0].click();", el)
        return True
    except CLICK_ERRORS:
        return False


def click_text(driver, text, css=None, timeout=5.0, exact=False):
    """보이는 글자로 누르고, 실패할 때만 짧은 CSS를 한 번 더 시도한다."""
    for el in find_text(driver, text, exact, timeout)[:3]:
        if click_element(driver, el):
            return True
    if css:
        try:
            return click_element(driver, driver.find_element(By.CSS_SELECTOR, css))
        except CLICK_ERRORS:
            return False
    return False


def press(driver, *keys):
    try:
        ActionChains(driver).send_keys(*keys).perform()
        return True
    except CLICK_ERRORS:
        return False


def press_shift(driver, key):
    try:
        ActionChains(driver).key_down(Keys.SHIFT).send_keys(key).key_up(Keys.SHIFT).perform()
        return True
    except CLICK_ERRORS:
        return False


def body_text(driver):
    try:
        return driver.execute_script("return document.body.innerText || '';") or ""
    except CLICK_ERRORS:
        return ""


# ---------------------------------------------------------------- 탭
def keep_single_tab(driver, main_handle):
    """학습 중 생긴 추가 탭을 닫고 원래 탭만 남긴다."""
    try:
        for h in list(driver.window_handles):
            if h != main_handle:
                driver.switch_to.window(h)
                driver.close()
        driver.switch_to.window(main_handle)
    except WebDriverException:
        pass


def open_stage(driver, main_handle, link_text, css):
    """세트 화면에서 학습 링크를 누른다. 새 탭으로 열리면 그 주소를 원래 탭에서 연다."""
    before = set(driver.window_handles)
    if not click_text(driver, link_text, css=css, timeout=5):
        return False
    time.sleep(1.5)
    new = [h for h in driver.window_handles if h not in before]
    if new:
        try:
            driver.switch_to.window(new[0])
            url = driver.current_url
        except WebDriverException:
            url = None
        keep_single_tab(driver, main_handle)
        if url:
            driver.get(url)
            time.sleep(1.5)
    return True


# ---------------------------------------------------------------- 뜻 비교
_TAG_RE = re.compile(r"\[(명|동|형|부)\]")
_STRIP_RE = re.compile(r"[\s/,·①-⑳]")
_SPLIT_RE = re.compile(r"[/,;·\n①-⑳]")
HANGUL = re.compile(r"[가-힣]")
LATIN = re.compile(r"[A-Za-z]")


def normalize(s):
    """[명][동][형][부], 공백, 슬래시, 쉼표, 가운데점, ①②③을 지운다."""
    return _STRIP_RE.sub("", _TAG_RE.sub("", s or ""))


def split_pieces(s):
    """뜻을 조각으로 나눈다(정규화된 조각 리스트)."""
    out = []
    for p in _SPLIT_RE.split(_TAG_RE.sub("\n", s or "")):
        p = normalize(p)
        if p and p not in out:
            out.append(p)
    return out


def first_meaning(s):
    """입력용: 품사 표시를 뺀 첫 번째 뜻 한 조각 (띄어쓰기는 그대로)."""
    for p in _SPLIT_RE.split(_TAG_RE.sub("\n", s or "")):
        if p.strip():
            return p.strip()
    return s or ""


def meaning_score(pieces, meaning, option_text):
    """단어장 뜻과 보기 문장이 얼마나 겹치는지. 조각이 상대 문장에 들어 있으면 점수."""
    opt = normalize(option_text)
    full = normalize(meaning)
    if not opt or not full:
        return 0
    score = 0
    if opt == full:
        score += 10
    score += sum(1 for p in pieces if p in opt)
    score += sum(1 for q in split_pieces(option_text) if q in full)
    return score


# ---------------------------------------------------------------- 단어장
_CARD_SELECTORS = (
    "#tab_set_all .flip-card",
    "#tab_set_all .card-list > div",
    ".flip-card",
    "#tab_set_all > div > div",
)

_CARD_LINES_JS = r"""
const out = [];
for (const card of document.querySelectorAll(arguments[0])) {
  const lines = [];
  const w = document.createTreeWalker(card, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = w.nextNode())) {
    const p = n.parentElement;
    if (p && ['SCRIPT', 'STYLE'].includes(p.tagName)) continue;
    const t = n.textContent.replace(/\s+/g, ' ').trim();
    if (t) lines.push(t);
  }
  out.push(lines);
}
return out;
"""


def _parse_card(lines):
    """[영어, 뜻 줄..., 예문(영어 문장) 이후 전부] 로 나눈다."""
    word, meaning, examples = None, [], []
    for line in lines:
        if word is None:
            if LATIN.search(line) and not HANGUL.search(line):
                word = line
            continue
        is_sentence = LATIN.search(line) and not HANGUL.search(line) and len(line.split()) >= 3
        if examples or is_sentence:
            examples.append(line)
        elif HANGUL.search(line):
            meaning.append(line)
    return word, meaning, examples


def word_get(driver):
    """세트 화면의 단어장을 읽는다. 0번은 비워 두는 기존 형식.

    반환: {"en": [""...], "ko": [""...], "pieces": [[]...], "examples": [[]...]}
    """
    for _ in range(3):  # 아래쪽 카드가 늦게 그려지는 경우를 위해 끝까지 내려 본다
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(0.5)
    driver.execute_script("window.scrollTo(0, 0);")

    words = {"en": [""], "ko": [""], "pieces": [[]], "examples": [[]]}
    for css in _CARD_SELECTORS:
        cards = driver.execute_script(_CARD_LINES_JS, css) or []
        parsed = [_parse_card(lines) for lines in cards]
        good = [p for p in parsed if p[0] and p[1]]
        if not cards or len(good) < max(1, len(cards) * 0.6):
            continue
        for en, meaning, examples in good:
            words["en"].append(en)
            words["ko"].append(" / ".join(meaning))
            words["pieces"].append(split_pieces("\n".join(meaning)))
            words["examples"].append(examples)
        break
    return words


def load_words(driver, set_url):
    """word_get을 감싸서, 실패해도 프로그램을 끄지 않고 빈 단어장을 돌려준다."""
    empty = {"en": [""], "ko": [""], "pieces": [[]], "examples": [[]]}
    try:
        driver.get(set_url)
        time.sleep(2)
        words = word_get(driver)
    except (WebDriverException, ValueError, TypeError):
        print("단어장을 읽지 못했습니다. 리콜·스펠은 뜻 없이 진행합니다.")
        return empty
    if len(words["en"]) <= 1:
        print("단어장이 비어 있습니다. 리콜·스펠은 뜻 없이 진행합니다.")
    return words


def word_count(words):
    return len(words["en"]) - 1


def step_limit(words):
    """카드 수가 N이면 각 단계는 최대 N*4번 반복한다(단어장을 못 읽으면 N=30)."""
    return (word_count(words) or 30) * 4
