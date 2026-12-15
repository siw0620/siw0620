"""암기학습 (/Memorize/): 덮개를 열고 '이제 알아요'만 누른다. 구간이 남으면 이어서 돈다."""
import time

from selenium.webdriver.common.keys import Keys

from utility import click_element, click_text, find_text, open_stage, press, press_shift, step_limit, text_visible

START = "암기 학습 시작"          # "암기 학습 시작 (1구간)"처럼 구간 번호가 붙는다
COVER = "커버를 클릭하여"          # 초록 덮개 문구
KNOW = "이제 알아요"               # 단축키 SHIFT+SPACE. "나중에 한번 더"는 누르지 않는다
SECTION = "카드 학습 시작"         # "제 N구간 M 카드 학습 시작": 누르지 않고 기다린다


def _advanced(driver):
    """'이제 알아요' 처리 뒤 다음 상태로 넘어갔는지."""
    return (text_visible(driver, COVER) or text_visible(driver, SECTION)
            or text_visible(driver, START) or not text_visible(driver, KNOW))


def run(driver, main_handle, words):
    if not open_stage(driver, main_handle, "암기학습", 'a[href*="/Memorize/"]'):
        print("못 찾음: 암기학습 → 암기 건너뜀")
        return
    limit = step_limit(words)
    steps = 0
    while steps < limit:
        if not click_text(driver, START, timeout=5):
            break                                  # 시작 버튼이 더 없으면 암기 종료
        time.sleep(1.2)
        idle = 0
        while steps < limit:
            steps += 1
            if text_visible(driver, SECTION):      # 구간 안내: 클릭하지 않고 기다림
                time.sleep(0.8)
                continue
            if text_visible(driver, START):        # 시작 창으로 돌아옴 → 다음 구간
                break
            cover = find_text(driver, COVER)
            if cover:
                idle = 0
                press(driver, Keys.SPACE)
                time.sleep(0.4)
                if text_visible(driver, COVER):
                    click_element(driver, cover[0])
                    time.sleep(0.4)
            know = find_text(driver, KNOW, timeout=2)
            if know:
                idle = 0
                press_shift(driver, Keys.SPACE)
                time.sleep(0.6)
                if not _advanced(driver):
                    click_text(driver, KNOW, timeout=0)
                    time.sleep(0.6)
                continue
            idle += 1
            if idle >= 10:                         # 덮개도 버튼도 한참 안 보이면 끝
                break
            time.sleep(0.5)
        else:
            break
