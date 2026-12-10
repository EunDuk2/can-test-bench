import sys
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter
out, EPSC, SPECC, DBCC = sys.argv[1:5]
F="Arial"; thin=Side(style="thin",color="BFBFBF"); B=Border(left=thin,right=thin,top=thin,bottom=thin)
HF=Font(name=F,bold=True,color="FFFFFF"); HFILL=PatternFill("solid",fgColor="2F4F6F")
TCFILL=PatternFill("solid",fgColor="E8EEF4"); NOTE=Font(name=F,italic=True,color="666666")
def table(ws, r0, headers, rows, first_fill=None):
    for j,h in enumerate(headers,1):
        c=ws.cell(row=r0,column=j,value=h); c.font=HF; c.fill=HFILL; c.border=B
        c.alignment=Alignment(horizontal="center",vertical="center",wrap_text=True)
    for i,row in enumerate(rows,1):
        for j,v in enumerate(row,1):
            c=ws.cell(row=r0+i,column=j,value=v); c.font=Font(name=F,bold=(j==1 and bool(v) and first_fill is not None))
            c.border=B; c.alignment=Alignment(wrap_text=True,vertical="top")
            if first_fill is not None and row[0]: c.fill=first_fill
    return r0+len(rows)+1
def widths(ws, ws_): 
    for i,w in enumerate(ws_,1): ws.column_dimensions[get_column_letter(i)].width=w
def title(ws, r, text, size=12):
    c=ws.cell(row=r,column=1,value=text); c.font=Font(name=F,bold=True,size=size); return r+1

wb=Workbook()
# ── 표지 ──
ws=wb.active; ws.title="표지"; widths(ws,[24,70,40])
r=title(ws,1,"조향 제어기(EPS) 시험 명세 — 해피 케이스",14)+1
r=title(ws,r,"문서 정보")
r=table(ws,r,["항목","내용"],[
 ["문서 버전","0.2 (초안)"],["작성일","2026-12-11"],["작성자",""],
 ["시험 대상","조향 제어기 프로그램 lab1/ecu_sim/eps.py (커밋 %s)"%EPSC],
 ["기준 사양","docs/eps-spec.md, 규칙 EPS-01 ~ EPS-12 (커밋 %s)"%SPECC],
 ["기준 통신 정의","dbc/steering.dbc (커밋 %s)"%DBCC],
 ["시험 수준","소프트웨어 시험 (가상 CAN 버스, SIL 축소판)"],
 ["시험 환경","맥(Apple Silicon), Python 3.12.13, python-can 4.6.1 (udp_multicast, 239.74.163.2), cantools 45.3.1"],
 ["범위","정상 동작(해피 케이스). 명령 끊김·범위 밖 값·고장 등 이상 상황은 포함하지 않는다"],
])+1
r=title(ws,r,"용어")
r=table(ws,r,["용어","뜻"],[
 ["시험기","시험 프로그램. ADS·ESC 역할로 메시지를 보내고, EPS_STEER_STATUS를 받아 판정한다"],
 ["제어 중","EPS가 ADS의 요청을 따라 운전대를 돌리는 상태. EPS_STEER_STATUS.EPS_ACTIVE = 1"],
 ["요청각","ADS_STEER_CMD.STEER_ANGLE_REQ"],
 ["목표각","EPS_STEER_STATUS.EPS_ANGLE_CMD — EPS가 받아들인 각도"],
 ["현재각","EPS_STEER_STATUS.EPS_ANGLE_ACT — 지금 운전대 각도"],
 ["주기","20ms. 모든 메시지의 전송 주기 (DBC의 GenMsgCycleTime)"],
 ["t0","단계에서 값을 바꾼 첫 메시지를 시험기가 전송한 시각"],
 ["deg / raw","각도 단위는 deg(도), + = 왼쪽. 버스에는 0.1 deg 단위 정수(raw)로 실린다. 50.0 deg = raw 500"],
])+1
r=title(ws,r,"시트 구성")
r=table(ws,r,["시트","내용"],[
 ["공통 조건","공통 사전 조건(PRE), 사후 조건(POST), 판정 기준(CRIT)"],
 ["시험 케이스","시험 케이스별 단계, 기대 결과, 판정 기준"],
 ["추적성","사양 규칙별로 그것을 확인하는 시험 케이스"],
 ["실행 기록","시험을 실행한 뒤 결과를 적는 곳"],
])+1
r=title(ws,r,"개정 이력")
table(ws,r,["버전","내용","날짜"],[["0.1","초안. 해피 케이스 11개 (TC-01 ~ TC-10, TC-05는 a·b)","2026-12-09"],["0.2","CRIT-01(각도 일치) 삭제. 각도는 정확히 일치로 판정. 현재각의 허용 오차는 미정으로 남김","2026-12-11"]])

# ── 공통 조건 ──
ws=wb.create_sheet("공통 조건"); widths(ws,[12,26,78,34])
r=title(ws,1,"공통 사전 조건")
r=table(ws,r,["번호","이름","내용"],[
 ["PRE-01","제어기 새로 시작","시험 케이스마다 제어기 프로그램(eps.py)을 새로 시작한다. 앞 시험의 상태가 남지 않게 한다"],
 ["PRE-02","시험기 수신 중","시험기가 가상 버스에 연결되어 EPS_STEER_STATUS를 받은 시각과 함께 모두 기록하고 있다"],
 ["PRE-03","시험기 기본 전송 중","시험기가 20ms 주기로 다음을 전송하고 있다\n· ADS_STEER_CMD: STEER_ENABLE = 0, STEER_ANGLE_REQ = 0.0 deg, CMD_COUNTER는 전송마다 +1 (15 다음 0)\n· ESC_VEHICLE_SPEED: VEHICLE_SPEED = 0.00 km/h\n단계에서 값을 바꾸라고 한 시그널만 바꾸고, 나머지는 직전 값을 유지하며 계속 전송한다"],
])+1
r=title(ws,r,"공통 사후 조건")
r=table(ws,r,["번호","이름","내용"],[["POST-01","정리","시험기의 전송을 멈추고 제어기 프로그램을 종료한다"]])+1
r=title(ws,r,"공통 판정 기준")
ws.cell(row=r,column=1,value="각도(EPS_ANGLE_CMD, EPS_ANGLE_ACT)는 raw 값(0.1 deg 단위 정수)이 정확히 같아야 일치로 본다. 현재각(EPS_ANGLE_ACT)의 허용 오차는 아직 정하지 않았다 (docs/eps-spec.md의 '아직 정하지 않은 규칙'). 정하면 판정 기준을 추가한다. CRIT-01은 삭제한 번호다.").font=NOTE; r+=1
table(ws,r,["번호","이름","내용","근거"],[
 ["CRIT-02","응답 시간","t0부터, 기대 결과를 만족하는 첫 EPS_STEER_STATUS를 받은 시각까지가 40ms 이하다","EPS-11"],
 ["CRIT-03","현재각 도착 제한","t0부터, 현재각이 목표각과 같아지는 첫 EPS_STEER_STATUS를 받은 시각까지가 제한 시간 이하다.\n제한 시간 = (움직일 각도 ÷ 2 deg) × 20ms + 60ms","EPS-06으로 계산한 시간 + 응답 지연(EPS-11)과 주기 흔들림의 여유"],
 ["CRIT-04","한 주기 이동량","EPS_COUNTER가 연속인 두 EPS_STEER_STATUS 사이에서 현재각의 변화가 2.0 deg 이하다","EPS-06"],
 ["CRIT-05","상태 메시지 주기","연속한 1초 동안 받은 EPS_STEER_STATUS의 간격 평균이 20 ± 1ms이고, 각 간격이 10 ~ 30ms다. 한 번이라도 벗어나면 불합격","EPS-12"],
 ["CRIT-06","최소 수신 수","관찰 구간에 받은 EPS_STEER_STATUS가 (관찰 시간 ÷ 20ms)의 80% 이상이다","아무것도 받지 못한 채 합격하는 일을 막는다"],
 ["CRIT-07","구간 내내 성립","관찰 구간에 받은 모든 EPS_STEER_STATUS에서 기대 결과가 성립한다. 하나라도 어긋나면 불합격","'일어나면 안 되는 일'을 확인하는 시험에 쓴다"],
])

# ── 시험 케이스 ──
ws=wb.create_sheet("시험 케이스"); widths(ws,[9,20,34,16,22,6,56,46,46])
ON50="ADS_STEER_CMD를 STEER_ENABLE = 1, STEER_ANGLE_REQ = 50.0 deg로 바꾼다. 바꾼 첫 메시지의 전송 시각을 t0로 기록한다"
def arrive(a,ms): return ["","","","","", None, f"ADS_STEER_CMD를 STEER_ENABLE = 1, STEER_ANGLE_REQ = {a} deg로 바꾸고(t0), 현재각이 도착할 때까지 기다린다", f"EPS_ANGLE_ACT = {a} deg", f"CRIT-03: t0부터 {ms}ms 이하\n(준비 단계. 불합격이면 이후 단계를 진행하지 않는다)"]
T=[]
def tc(i,name,goal,rules,pre,steps):
    for k,s in enumerate(steps,1):
        if len(s)==9: row=s[:]; row[5]=k
        else: row=["","","","","",k]+list(s)
        if k==1: row[0:5]=[i,name,goal,rules,pre]
        T.append(row)
tc("TC-01","시작 상태","제어기가 시작 직후, 명령을 받기 전에 정해진 초기 상태를 내보내는지 확인한다","EPS-01","PRE-01, PRE-02\n(PRE-03 미적용: 시험기는 아무것도 전송하지 않는다)",[
 ("0.5초 동안 EPS_STEER_STATUS를 받는다","EPS_ACTIVE = 0\nEPS_CMD_TIMEOUT = 0\nEPS_FAULT = 0\nEPS_ANGLE_CMD = 0.0 deg\nEPS_ANGLE_ACT = 0.0 deg","CRIT-07\nCRIT-06: 20개 이상\nEPS_COUNTER는 판정하지 않는다 (시험기가 제어기의 첫 메시지를 놓칠 수 있다)")])
tc("TC-02","상태 메시지 주기","상태 메시지가 사양의 주기와 허용 범위로 나오는지 확인한다","EPS-08, EPS-12","PRE-01, PRE-02, PRE-03",[
 ("1초 동안 EPS_STEER_STATUS를 받고, 받은 시각을 기록한다","EPS_STEER_STATUS가 20ms 주기로 나온다","CRIT-05\nCRIT-06: 40개 이상")])
tc("TC-03","카운터","얼라이브 카운터가 전송마다 1씩 늘고 15 다음 0으로 도는지 확인한다","EPS-09","PRE-01, PRE-02, PRE-03",[
 ("1초 동안 EPS_STEER_STATUS를 받는다","각 메시지의 EPS_COUNTER = (직전 메시지의 EPS_COUNTER + 1)을 16으로 나눈 나머지","받은 모든 연속한 두 메시지에서 성립\nCRIT-06: 40개 이상")])
tc("TC-04","제어 시작과 목표각","켜기 요청과 요청각이 응답 시간 안에 상태 메시지에 반영되는지 확인한다","EPS-02, EPS-04, EPS-11","PRE-01, PRE-02, PRE-03",[
 (ON50,"EPS_ACTIVE = 1\nEPS_ANGLE_CMD = 50.0 deg","CRIT-02")])
for sfx,a,cmp_ in (("a","50.0","이하"),("b","-50.0","이상")):
    tc("TC-05"+sfx,"목표각 따라가기 (%s 방향)"%("왼쪽 +" if sfx=="a" else "오른쪽 −"),"현재각이 정해진 속도(한 주기 최대 2 deg)로 목표각을 따라가 도착하고, 넘어가지 않는지 확인한다","EPS-06","PRE-01, PRE-02, PRE-03",[
     (ON50.replace("50.0",a),f"EPS_ANGLE_ACT가 0.0 deg에서 {a} deg 쪽으로 변해 {a} deg에 도착한다",f"CRIT-03: t0부터 560ms 이하 (50 deg = 25주기 500ms + 60ms)\nCRIT-04: 이동하는 동안 모든 연속 메시지에서 성립\n받은 모든 EPS_ANGLE_ACT가 {a} deg {cmp_} (넘어가지 않음)"),
     ("도착한 뒤 0.5초 동안 EPS_STEER_STATUS를 받는다",f"EPS_ANGLE_ACT = {a} deg","CRIT-07\nCRIT-06: 20개 이상")])
tc("TC-06","마지막 조각","남은 차이가 2 deg보다 작을 때 2 deg를 채우지 않고 목표각에 맞추는지 확인한다","EPS-06","PRE-01, PRE-02, PRE-03",[
 arrive("50.0",560),
 ("STEER_ANGLE_REQ = 50.7 deg로 바꾼다 (STEER_ENABLE = 1 유지). 바꾼 첫 메시지의 전송 시각을 t0로 기록한다","EPS_ANGLE_ACT = 50.7 deg","t0부터 60ms 이하 (응답 시간 40ms + 한 주기 20ms)\n받은 모든 EPS_ANGLE_ACT가 50.7 deg 이하")])
tc("TC-07","제어 종료","끄기 요청이 응답 시간 안에 반영되고, 꺼진 뒤 목표각이 0이 되며 현재각이 유지되는지 확인한다","EPS-03, EPS-05, EPS-07, EPS-11","PRE-01, PRE-02, PRE-03",[
 arrive("30.0",360),
 ("STEER_ENABLE = 0으로 바꾼다 (STEER_ANGLE_REQ = 30.0 deg 유지). 바꾼 첫 메시지의 전송 시각을 t0로 기록한다","EPS_ACTIVE = 0\nEPS_ANGLE_CMD = 0.0 deg","CRIT-02"),
 ("이어서 1초 동안 EPS_STEER_STATUS를 받는다","EPS_ACTIVE = 0\nEPS_ANGLE_CMD = 0.0 deg\nEPS_ANGLE_ACT = 30.0 deg","CRIT-07\nCRIT-06: 40개 이상")])
tc("TC-08","꺼져 있을 때 요청각 무시","제어 중이 아닐 때 요청각이 바뀌어도 운전대가 움직이지 않는지 확인한다","EPS-03, EPS-05, EPS-07","PRE-01, PRE-02, PRE-03",[
 ("STEER_ANGLE_REQ = 50.0 deg로 바꾼다 (STEER_ENABLE = 0 유지). 0.5초 동안 EPS_STEER_STATUS를 받는다","EPS_ACTIVE = 0\nEPS_ANGLE_CMD = 0.0 deg\nEPS_ANGLE_ACT = 0.0 deg","CRIT-07\nCRIT-06: 20개 이상"),
 ("STEER_ANGLE_REQ = -30.0 deg로 바꾼다 (STEER_ENABLE = 0 유지). 0.5초 동안 EPS_STEER_STATUS를 받는다","EPS_ACTIVE = 0\nEPS_ANGLE_CMD = 0.0 deg\nEPS_ANGLE_ACT = 0.0 deg","CRIT-07\nCRIT-06: 20개 이상")])
tc("TC-09","다시 켜기","제어를 껐다가 다시 켜면, 유지되던 현재각에서 새 목표각으로 따라가는지 확인한다","EPS-02, EPS-04, EPS-06, EPS-11","PRE-01, PRE-02, PRE-03",[
 arrive("30.0",360),
 ("STEER_ENABLE = 0으로 바꾼다. 바꾼 첫 메시지의 전송 시각을 t0로 기록한다","EPS_ACTIVE = 0","CRIT-02\n(준비 단계)"),
 ("STEER_ENABLE = 1, STEER_ANGLE_REQ = 10.0 deg로 바꾼다. 바꾼 첫 메시지의 전송 시각을 t0로 기록한다","EPS_ACTIVE = 1\nEPS_ANGLE_CMD = 10.0 deg","CRIT-02"),
 ("현재각이 도착할 때까지 기다린다 (t0는 3단계의 값)","EPS_ANGLE_ACT가 30.0 deg에서 10.0 deg로 변해 도착한다","CRIT-03: t0부터 260ms 이하 (20 deg = 10주기 200ms + 60ms)\nCRIT-04\n받은 모든 EPS_ANGLE_ACT가 10.0 deg 이상")])
tc("TC-10","차속은 영향 없음","차속이 바뀌어도 제어 상태와 각도가 변하지 않는지 확인한다","EPS-10","PRE-01, PRE-02, PRE-03",[
 arrive("30.0",360),
 ("ESC_VEHICLE_SPEED의 VEHICLE_SPEED = 100.00 km/h로 바꾼다. 0.5초 동안 EPS_STEER_STATUS를 받는다","EPS_ACTIVE = 1\nEPS_ANGLE_CMD = 30.0 deg\nEPS_ANGLE_ACT = 30.0 deg","CRIT-07\nCRIT-06: 20개 이상"),
 ("VEHICLE_SPEED = 0.00 km/h로 바꾼다. 0.5초 동안 EPS_STEER_STATUS를 받는다","EPS_ACTIVE = 1\nEPS_ANGLE_CMD = 30.0 deg\nEPS_ANGLE_ACT = 30.0 deg","CRIT-07\nCRIT-06: 20개 이상")])
end=table(ws,1,["번호","이름","목적","확인하는 규칙","사전 조건","단계","동작 (시험기가 하는 일)","기대 결과 (EPS_STEER_STATUS)","판정 기준"],T,first_fill=TCFILL)
for rr in range(2,end): ws.cell(row=rr,column=6).alignment=Alignment(horizontal="center",vertical="top")
ws.cell(row=end+1,column=1,value="모든 시험 케이스의 사후 조건은 POST-01. PRE·POST·CRIT 번호는 '공통 조건' 시트, EPS 번호는 docs/eps-spec.md 기준.").font=NOTE
ws.freeze_panes="C2"

# ── 추적성 ──
ws=wb.create_sheet("추적성"); widths(ws,[12,60,40])
tr={"EPS-01":("시작 상태","TC-01"),"EPS-02":("STEER_ENABLE = 1이면 제어 중","TC-04, TC-09"),"EPS-03":("STEER_ENABLE = 0이면 제어 중이 아님","TC-07, TC-08"),
"EPS-04":("제어 중: 목표각 = 요청각","TC-04, TC-09"),"EPS-05":("제어 중이 아님: 목표각 = 0","TC-07, TC-08"),"EPS-06":("제어 중: 현재각이 한 주기 최대 2 deg로 목표각을 따라감","TC-05a, TC-05b, TC-06, TC-09"),
"EPS-07":("제어 중이 아님: 현재각 유지","TC-07, TC-08"),"EPS-08":("상태 메시지 20ms 주기","TC-02"),"EPS-09":("카운터 +1, 15 다음 0","TC-03"),
"EPS-10":("차속은 저장만","TC-10"),"EPS-11":("응답 시간 40ms","TC-04, TC-07, TC-09"),"EPS-12":("주기 허용 범위","TC-02")}
table(ws,1,["규칙","요약","확인하는 시험 케이스"],[[k,v[0],v[1]] for k,v in tr.items()])
ws.cell(row=len(tr)+3,column=1,value="시험 케이스가 비어 있는 규칙이 있으면 시험이 빠진 것이다. 규칙의 정확한 문장은 docs/eps-spec.md.").font=NOTE

# ── 실행 기록 ──
ws=wb.create_sheet("실행 기록"); widths(ws,[13,12,18,10,7,10,44,34])
ws.cell(row=1,column=1,value="시험을 실행한 뒤 2행부터 한 줄씩 적는다. 결과는 합격 / 불합격 / 미실행 중 하나. 아래 회색 줄은 적는 방법을 보여 주는 예시이며 실제 실행 결과가 아니다 (지우고 쓴다).").font=NOTE
table(ws,2,["실행일","실행자","시험 대상 버전","시험 케이스","단계","결과","실제 측정값","결함 번호 / 비고"],
 [["(예시) 2026-12-10","(예시)","(예시) 커밋 %s"%EPSC,"TC-04",1,"합격","(예시) 응답 시간 18ms, EPS_ANGLE_CMD = 50.0 deg","(예시)"]])
for c in ws[3]: c.font=NOTE

# ── 다듬기: 열 너비·행 높이·정렬·병합 ──
import math
LH = 15.0          # 한 줄 높이(pt)
PAD = 6.0
LABEL = PatternFill("solid", fgColor="F2F2F2")
def wlen(t): return sum(1.8 if ord(ch) > 0x2E80 else 1 for ch in t)
def lines(v, width):
    if v is None or v == "": return 1
    per = max(4, width * 1.1 - 4)
    return sum(max(1, math.ceil(wlen(par) / per)) for par in str(v).split("\n"))
def colw(ws, j): return ws.column_dimensions[get_column_letter(j)].width or 10
def is_header(c): return c.fill is not None and c.fill.fgColor is not None and c.fill.fgColor.rgb == "002F4F6F"
def polish(ws, center_cols=(), label_col=None):
    merged_multi = {}
    for rng in ws.merged_cells.ranges:
        if rng.max_row > rng.min_row: merged_multi[(rng.min_row, rng.min_col)] = rng
    covered = {(r, c) for rng in ws.merged_cells.ranges for r in range(rng.min_row, rng.max_row + 1) for c in range(rng.min_col, rng.max_col + 1)}
    for row in ws.iter_rows():
        r = row[0].row; need = 1; hdr = any(is_header(c) for c in row); big = any(c.value and c.font and c.font.sz and c.font.sz >= 12 for c in row)
        for c in row:
            if c.value is None: continue
            if hdr and is_header(c):
                c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            elif big:
                c.alignment = Alignment(horizontal="left", vertical="center")
            elif c.border is not None and c.border.left is not None and c.border.left.style:
                h = "center" if c.column in center_cols else "left"
                c.alignment = Alignment(horizontal=h, vertical="center", wrap_text=True, indent=(1 if h == "left" else 0))
                if label_col and c.column == label_col:
                    c.fill = LABEL; c.font = Font(name=F, bold=True)
                if (r, c.column) not in merged_multi and not ((r, c.column) in covered and (r, c.column) not in merged_multi):
                    need = max(need, lines(c.value, colw(ws, c.column)))
            else:
                c.alignment = Alignment(horizontal="left", vertical="center")   # 각주
        ws.row_dimensions[r].height = 26 if hdr else (24 if big else need * LH + PAD)
    for (r0, c0), rng in merged_multi.items():   # 병합 칸의 글이 잘리지 않게
        need = lines(ws.cell(row=r0, column=c0).value, colw(ws, c0)) * LH + PAD
        total = sum(ws.row_dimensions[r].height for r in range(rng.min_row, rng.max_row + 1))
        if need > total: ws.row_dimensions[rng.max_row].height += need - total
    ws.sheet_view.showGridLines = False

# 시험 케이스: 같은 시험의 번호·이름·목적·규칙·사전 조건을 세로로 병합
ws = wb["시험 케이스"]
starts = [r for r in range(2, end) if ws.cell(row=r, column=1).value]
for a, b in zip(starts, starts[1:] + [end]):
    for r in range(a, b):
        for j in range(1, 10): ws.cell(row=r, column=j).fill = TCFILL if j <= 5 else PatternFill(fill_type=None)
    if b - 1 > a:
        for j in range(1, 6): ws.merge_cells(start_row=a, start_column=j, end_row=b - 1, end_column=j)
widths(ws, [10, 22, 36, 16, 24, 7, 58, 44, 48])
polish(ws, center_cols=(1, 4, 6))
for r in range(2, end):
    ws.cell(row=r, column=1).font = Font(name=F, bold=True)

ws = wb["표지"]; widths(ws, [22, 76, 16]); polish(ws, label_col=1, center_cols=(3,))
ws = wb["공통 조건"]; widths(ws, [12, 24, 80, 44]); polish(ws, center_cols=(1,))
for row in ws.iter_rows():
    c = row[0]
    if c.value and str(c.value)[:3] in ("PRE", "POS", "CRI"): c.font = Font(name=F, bold=True)
ws = wb["추적성"]; widths(ws, [12, 62, 40]); polish(ws, center_cols=(1,))
for row in ws.iter_rows(min_row=2):
    if row[0].value and str(row[0].value).startswith("EPS"): row[0].font = Font(name=F, bold=True)
ws = wb["실행 기록"]; widths(ws, [16, 12, 20, 12, 7, 10, 48, 34]); polish(ws, center_cols=(1, 2, 4, 5, 6))
for c in ws[3]: c.font = NOTE
ws.freeze_panes = "A3"
for w in wb: w.sheet_view.zoomScale = 110

wb.save(out)
print("TC", sum(1 for r in T if r[0]), "개, 단계", len(T), "개")
