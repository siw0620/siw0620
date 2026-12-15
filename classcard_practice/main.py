"""단어장 연습 도구: 로그인 → 반 선택 → 세트 선택 → 암기 → 리콜 → 스펠.

점수 평가 테스트는 다루지 않는다(직접 응시).
"""
import re
import time

from selenium import webdriver
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from handler import memorize_learning, recall_learning, spelling_learning
from utility import BASE_URL, CLICK_ERRORS, clear_screen, keep_single_tab, load_config, load_words

_LINKS_JS = r"""
const seen = new Set(), out = [];
for (const a of document.querySelectorAll('a[href]')) {
  const href = a.href.split('#')[0];
  if (!href.includes(arguments[0]) || seen.has(href)) continue;
  seen.add(href);
  const name = (a.innerText || a.textContent || '').trim().split('\n')[0].trim();
  out.push([href, name]);
}
return out;
"""


def make_driver():
    options = webdriver.ChromeOptions()
    options.add_argument("--start-maximized")
    return webdriver.Chrome(options=options)


# ---------------------------------------------------------------- 로그인
def _first(driver, selectors):
    for css in selectors:
        for el in driver.find_elements(By.CSS_SELECTOR, css):
            if el.is_displayed():
                return el
    return None


def login(driver, config):
    driver.get(BASE_URL + "/Login")
    time.sleep(2)
    user = config.get("id") or config.get("ID") or config.get("username")
    pw = config.get("pw") or config.get("PW") or config.get("password")
    ok = False
    if user and pw:
        try:
            id_box = _first(driver, ("#login_id", 'input[name="login_id"]', 'input[type="text"]', 'input[type="email"]'))
            pw_box = _first(driver, ("#login_pwd", 'input[name="login_pwd"]', 'input[type="password"]'))
            if id_box and pw_box:
                id_box.clear()
                id_box.send_keys(user)
                pw_box.clear()
                pw_box.send_keys(pw, Keys.ENTER)
                end = time.time() + 8
                while time.time() < end and "/Login" in driver.current_url:
                    time.sleep(0.5)
                ok = "/Login" not in driver.current_url
        except CLICK_ERRORS:
            ok = False
    if not ok:
        input("자동 로그인에 실패했습니다. 열린 창에서 직접 로그인한 뒤 엔터: ")


# ---------------------------------------------------------------- 선택
def _links(driver, part):
    try:
        return driver.execute_script(_LINKS_JS, part) or []
    except CLICK_ERRORS:
        return []


def _pick(items, title):
    for i, (_, name) in enumerate(items, 1):
        print(f"{i}. {name or '(이름 없음)'}")
    while True:
        raw = input(f"{title} 번호: ").strip()
        if raw.isdigit() and 1 <= int(raw) <= len(items):
            return items[int(raw) - 1]
        print(f"1~{len(items)} 사이 번호를 입력하세요.")


def choose_class(driver):
    driver.get(BASE_URL + "/Main")
    time.sleep(2)
    classes = _links(driver, "/ClassMain/")
    if not classes:
        input("반 목록을 찾지 못했습니다. 창에서 원하는 반을 연 뒤 엔터: ")
        return driver.current_url
    if len(classes) == 1:
        return classes[0][0]
    clear_screen()
    return _pick(classes, "반")[0]


def choose_set(driver, class_url):
    driver.get(class_url)
    time.sleep(2)
    driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
    time.sleep(1)
    sets = [s for s in _links(driver, "/set/") if re.search(r"/set/\d+", s[0])]
    if not sets:
        input("세트 목록을 찾지 못했습니다. 창에서 원하는 세트를 연 뒤 엔터: ")
        return driver.current_url
    clear_screen()
    return _pick(sets, "세트")[0]


# ---------------------------------------------------------------- 실행
STAGES = (
    ("암기", memorize_learning.run),
    ("리콜", recall_learning.run),
    ("스펠", spelling_learning.run),
)


def run_stages(driver, main_handle, set_url, words):
    for name, stage in STAGES:
        print(f"{name} 시작")
        result = None
        try:
            driver.get(set_url)
            time.sleep(1.5)
            result = stage(driver, main_handle, words)
        except WebDriverException as e:
            print(f"{name} 중단: {type(e).__name__}")
        keep_single_tab(driver, main_handle)
        try:
            driver.get(set_url)                    # 세트 화면으로 돌아온 다음 다음 단계로
            time.sleep(1.5)
        except WebDriverException:
            pass
        if name == "스펠" and result:
            print(f"{name} 끝 (모름 {result}번)")
        else:
            print(f"{name} 끝")


def main():
    config = load_config()
    driver = make_driver()
    try:
        main_handle = driver.current_window_handle
        login(driver, config)
        keep_single_tab(driver, main_handle)
        class_url = choose_class(driver)
        while True:
            set_url = choose_set(driver, class_url)
            words = load_words(driver, set_url)
            run_stages(driver, main_handle, set_url, words)
            if input("계속하려면 엔터, 종료는 q: ").strip().lower() == "q":
                break
    finally:
        try:
            driver.quit()
        except WebDriverException:
            pass


if __name__ == "__main__":
    main()
