//+------------------------------------------------------------------+
//| XAU1P_Research_v004.mq5                                          |
//| EA nghien cuu vang MOT LENH, nhieu engine + bo dieu phoi.        |
//| Ban RESEARCH: mac dinh SHADOW (lenh ao, khong gui lenh).          |
//| TRADE chi chay trong Strategy Tester hoac tai khoan DEMO.        |
//| Tai khoan THAT bi khoa cung trong ban nay.                        |
//| Cong thuc: xem SPEC_EA.md (cung thu muc nghien cuu).             |
//| v004: them engine V13 (Zumi V13.0 PP3 4 diem, M5) voi SL xa       |
//| 4.5xATR va TP gan 0.45xATR: mo phong R3 thang 87-91% nhung R/lenh |
//| ~0 (2024 -0.001, 2025 +0.015) -> GAN HOA VON, CHUA CO LAI.       |
//+------------------------------------------------------------------+
#property copyright "research build, no warranty"
#property version   "1.30"
#property tester_file "XAU1P_news_utc.csv"

#include <Trade\Trade.mqh>

//--- che do
enum ENUM_RUN_MODE { MODE_SHADOW = 0, MODE_TRADE = 1 };

input group "Che do"
input ENUM_RUN_MODE InpMode          = MODE_SHADOW; // SHADOW = lenh ao; TRADE = chi tester/demo
input long          InpMagic         = 26120901;    // magic rieng cua EA nay
input int           InpServerUtcOffH = 0;           // gio server - UTC (dung trong tester; Exness = 0)

input group "Engine (bat/tat rieng)"
input bool InpEngA  = false;  // A: squeeze M5 + H1 EMA50/200
input bool InpEngB  = false;  // B: FVG M15 + retest M5
input bool InpEngC  = false;  // C: quet bien phien A + RSI14 M5
input bool InpEngD  = false;  // D: RSI-BB M5 khi H1 ADX<20
input bool InpEngZ2 = false;  // Z2: Zumi PP2 chuyen the (M15)
input bool InpEngZ3 = false;  // Z3: Zumi PP3 chuyen the (M5)
input bool InpEngV13 = true; // V13: Zumi V13.0 PP3 4 diem M5, SL xa/TP gan (thang cao, ~hoa von)

input group "Rui ro va thuc thi"
input double InpRiskPct        = 0.25;  // % von mat neu cham SL (toi da 1.0)
input double InpMaxSpreadUsd   = 0.60;  // spread toi da (USD gia) de vao lenh
input double InpCommissionLot  = 0.0;   // phi/lot khu hoi theo tien tai khoan
input int    InpDeviationPts   = 30;    // truot toi da (points)
input double InpDailyStopPct   = 2.0;   // lo trong ngay (% von dau ngay) -> ngung vao lenh moi
input int    InpInflightSec    = 30;    // cho xac nhan lenh toi da (giay)

input group "Tin tuc"
input string InpNewsFile       = "XAU1P_news_utc.csv"; // file UTC "YYYY.MM.DD HH:MI" moi dong
input int    InpNewsBeforeMin  = 30;
input int    InpNewsAfterMin   = 30;
input bool   InpNewsRequired   = true;  // thieu ca file lan danh sach nhung -> khong vao lenh moi (an toan)
input bool   InpNewsEmbedded   = true;  // khong doc duoc file -> dung danh sach CPI/NFP/FOMC nhung trong EA

input group "Nhat ky"
input string InpLogFile        = "XAU1P_v004_log.csv"; // ghi vao thu muc Common\Files

//--- hang so
const string EA_TAG  = "XAU1P";
const string EA_VER  = "v004";
const string PRIORITY = "V13,C,B,Z3,A,D,Z2";   // khoa truoc trong PREREG_R1

//--- cau truc ung vien
struct Cand
  {
   string   engine;
   int      side;        // 1 buy, -1 sell
   double   sl;
   double   tp_r;        // >0: TP theo R
   double   tp_price;    // >0: TP theo gia (vung S/R)
   int      timeout_min;
   string   note;
  };

struct Zone { double a; double b; int n; };

struct ShadowPos
  {
   bool     active;
   string   engine;
   int      side;
   double   entry, sl, tp, risk;
   datetime t_open;
   int      timeout_min;
  };

//--- bien toan cuc
string   g_sym;
CTrade   g_trade;
int      hATR5, hRSI5_14, hRSI5_6, hBB5, hATR15, hRSI15_14, hEMA50_H1, hEMA200_H1, hADX_H1, hATR_H1;
datetime g_lastM5 = 0, g_lastM15 = 0, g_lastH1 = 0;
Zone     g_sup[], g_res[];
datetime g_news[];
//--- danh sach tin nhung (UTC, CPI/NFP/FOMC 2019-2027, cung nguon voi XAU1P_news_utc.csv)
string g_newsEmb[] =
  {
   "2019.01.04 13:30", "2019.01.11 13:30", "2019.01.30 19:00", "2019.02.01 13:30", "2019.02.13 13:30", "2019.03.08 13:30",
   "2019.03.12 12:30", "2019.03.20 18:00", "2019.04.05 12:30", "2019.04.10 12:30", "2019.05.01 18:00", "2019.05.03 12:30",
   "2019.05.10 12:30", "2019.06.07 12:30", "2019.06.12 12:30", "2019.06.19 18:00", "2019.07.05 12:30", "2019.07.11 12:30",
   "2019.07.31 18:00", "2019.08.02 12:30", "2019.08.13 12:30", "2019.09.06 12:30", "2019.09.12 12:30", "2019.09.18 18:00",
   "2019.10.04 12:30", "2019.10.10 12:30", "2019.10.30 18:00", "2019.11.01 12:30", "2019.11.13 13:30", "2019.12.06 13:30",
   "2019.12.11 13:30", "2019.12.11 19:00", "2020.01.10 13:30", "2020.01.14 13:30", "2020.01.29 19:00", "2020.02.07 13:30",
   "2020.02.13 13:30", "2020.03.03 15:00", "2020.03.06 13:30", "2020.03.11 12:30", "2020.03.15 21:00", "2020.03.23 12:00",
   "2020.04.03 12:30", "2020.04.10 12:30", "2020.04.29 18:00", "2020.05.08 12:30", "2020.05.12 12:30", "2020.06.05 12:30",
   "2020.06.10 12:30", "2020.06.10 18:00", "2020.07.02 12:30", "2020.07.14 12:30", "2020.07.29 18:00", "2020.08.07 12:30",
   "2020.08.12 12:30", "2020.09.04 12:30", "2020.09.11 12:30", "2020.09.16 18:00", "2020.10.02 12:30", "2020.10.13 12:30",
   "2020.11.05 19:00", "2020.11.06 13:30", "2020.11.12 13:30", "2020.12.04 13:30", "2020.12.10 13:30", "2020.12.16 19:00",
   "2021.01.08 13:30", "2021.01.13 13:30", "2021.01.27 19:00", "2021.01.27 19:30", "2021.02.05 13:30", "2021.02.10 13:30",
   "2021.03.05 13:30", "2021.03.10 13:30", "2021.03.17 18:00", "2021.03.17 18:30", "2021.04.02 12:30", "2021.04.13 12:30",
   "2021.04.28 18:00", "2021.04.28 18:30", "2021.05.07 12:30", "2021.05.12 12:30", "2021.06.04 12:30", "2021.06.10 12:30",
   "2021.06.16 18:00", "2021.06.16 18:30", "2021.07.02 12:30", "2021.07.13 12:30", "2021.07.28 18:00", "2021.07.28 18:30",
   "2021.08.06 12:30", "2021.08.11 12:30", "2021.09.03 12:30", "2021.09.14 12:30", "2021.09.22 18:00", "2021.09.22 18:30",
   "2021.10.08 12:30", "2021.10.13 12:30", "2021.11.03 18:00", "2021.11.03 18:30", "2021.11.05 12:30", "2021.11.10 13:30",
   "2021.12.03 13:30", "2021.12.10 13:30", "2021.12.15 19:00", "2021.12.15 19:30", "2022.01.07 13:30", "2022.01.12 13:30",
   "2022.01.26 19:00", "2022.01.26 19:30", "2022.02.04 13:30", "2022.02.10 13:30", "2022.03.04 13:30", "2022.03.10 13:30",
   "2022.03.16 18:00", "2022.03.16 18:30", "2022.04.01 12:30", "2022.04.12 12:30", "2022.05.04 18:00", "2022.05.04 18:30",
   "2022.05.06 12:30", "2022.05.11 12:30", "2022.06.03 12:30", "2022.06.10 12:30", "2022.06.15 18:00", "2022.06.15 18:30",
   "2022.07.08 12:30", "2022.07.13 12:30", "2022.07.27 18:00", "2022.07.27 18:30", "2022.08.05 12:30", "2022.08.10 12:30",
   "2022.09.02 12:30", "2022.09.13 12:30", "2022.09.21 18:00", "2022.09.21 18:30", "2022.10.07 12:30", "2022.10.13 12:30",
   "2022.11.02 18:00", "2022.11.02 18:30", "2022.11.04 12:30", "2022.11.10 13:30", "2022.12.02 13:30", "2022.12.13 13:30",
   "2022.12.14 19:00", "2022.12.14 19:30", "2023.01.06 13:30", "2023.01.12 13:30", "2023.02.01 19:00", "2023.02.01 19:30",
   "2023.02.03 13:30", "2023.02.14 13:30", "2023.03.10 13:30", "2023.03.14 12:30", "2023.03.22 18:00", "2023.03.22 18:30",
   "2023.04.07 12:30", "2023.04.12 12:30", "2023.05.03 18:00", "2023.05.03 18:30", "2023.05.05 12:30", "2023.05.10 12:30",
   "2023.06.02 12:30", "2023.06.13 12:30", "2023.06.14 18:00", "2023.06.14 18:30", "2023.07.07 12:30", "2023.07.12 12:30",
   "2023.07.26 18:00", "2023.07.26 18:30", "2023.08.04 12:30", "2023.08.10 12:30", "2023.09.01 12:30", "2023.09.13 12:30",
   "2023.09.20 18:00", "2023.09.20 18:30", "2023.10.06 12:30", "2023.10.12 12:30", "2023.11.01 18:00", "2023.11.01 18:30",
   "2023.11.03 12:30", "2023.11.14 13:30", "2023.12.08 13:30", "2023.12.12 13:30", "2023.12.13 19:00", "2023.12.13 19:30",
   "2024.01.05 13:30", "2024.01.11 13:30", "2024.01.31 19:00", "2024.01.31 19:30", "2024.02.02 13:30", "2024.02.13 13:30",
   "2024.03.08 13:30", "2024.03.12 12:30", "2024.03.20 18:00", "2024.03.20 18:30", "2024.04.05 12:30", "2024.04.10 12:30",
   "2024.05.01 18:00", "2024.05.01 18:30", "2024.05.03 12:30", "2024.05.15 12:30", "2024.06.07 12:30", "2024.06.12 12:30",
   "2024.06.12 18:00", "2024.06.12 18:30", "2024.07.05 12:30", "2024.07.11 12:30", "2024.07.31 18:00", "2024.07.31 18:30",
   "2024.08.02 12:30", "2024.08.14 12:30", "2024.09.06 12:30", "2024.09.11 12:30", "2024.09.18 18:00", "2024.09.18 18:30",
   "2024.10.04 12:30", "2024.10.10 12:30", "2024.11.01 12:30", "2024.11.07 19:00", "2024.11.07 19:30", "2024.11.13 13:30",
   "2024.12.06 13:30", "2024.12.11 13:30", "2024.12.18 19:00", "2024.12.18 19:30", "2025.01.10 13:30", "2025.01.15 13:30",
   "2025.01.29 19:00", "2025.01.29 19:30", "2025.02.07 13:30", "2025.02.12 13:30", "2025.03.07 13:30", "2025.03.12 12:30",
   "2025.03.19 18:00", "2025.03.19 18:30", "2025.04.04 12:30", "2025.04.10 12:30", "2025.05.02 12:30", "2025.05.07 18:00",
   "2025.05.07 18:30", "2025.05.13 12:30", "2025.06.06 12:30", "2025.06.11 12:30", "2025.06.18 18:00", "2025.06.18 18:30",
   "2025.07.03 12:30", "2025.07.15 12:30", "2025.07.30 18:00", "2025.07.30 18:30", "2025.08.01 12:30", "2025.08.12 12:30",
   "2025.09.05 12:30", "2025.09.11 12:30", "2025.09.17 18:00", "2025.09.17 18:30", "2025.10.24 12:30", "2025.10.29 18:00",
   "2025.10.29 18:30", "2025.11.20 13:30", "2025.12.10 19:00", "2025.12.10 19:30", "2025.12.16 13:30", "2025.12.18 13:30",
   "2026.01.09 13:30", "2026.01.13 13:30", "2026.01.28 19:00", "2026.01.28 19:30", "2026.02.11 13:30", "2026.02.13 13:30",
   "2026.03.06 13:30", "2026.03.11 12:30", "2026.03.18 18:00", "2026.03.18 18:30", "2026.04.03 12:30", "2026.04.10 12:30",
   "2026.04.29 18:00", "2026.04.29 18:30", "2026.05.08 12:30", "2026.05.12 12:30", "2026.06.05 12:30", "2026.06.10 12:30",
   "2026.06.17 18:00", "2026.06.17 18:30", "2026.07.02 12:30", "2026.07.14 12:30", "2026.07.29 18:00", "2026.07.29 18:30",
   "2026.08.07 12:30", "2026.08.12 12:30", "2026.09.04 12:30", "2026.09.11 12:30", "2026.09.16 18:00", "2026.09.16 18:30",
   "2026.10.02 12:30", "2026.10.14 12:30", "2026.10.28 18:00", "2026.10.28 18:30", "2026.11.06 13:30", "2026.11.10 13:30",
   "2026.12.04 13:30", "2026.12.09 19:00", "2026.12.09 19:30", "2027.01.27 19:00", "2027.01.27 19:30", "2027.03.17 18:00",
   "2027.03.17 18:30", "2027.04.28 18:00", "2027.04.28 18:30", "2027.06.09 18:00", "2027.06.09 18:30", "2027.07.28 18:00",
   "2027.07.28 18:30", "2027.09.15 18:00", "2027.09.15 18:30", "2027.10.27 18:00", "2027.10.27 18:30", "2027.12.08 19:00",
   "2027.12.08 19:30"
  };
string g_newsSrc = "none";
bool     g_newsOk = false;
bool     g_inflight = false;
datetime g_inflightAt = 0;
ShadowPos g_sh;
double   g_dayStartEq = 0;
int      g_day = -1;
int      g_log = INVALID_HANDLE;
// trang thai cho cac engine nhieu buoc
double   g_fvgTop[2], g_fvgBot[2];  int g_fvgLeft[2];          // [0]=buy [1]=sell
double   g_swHi[2], g_swLo[2];      int g_swLeft[2];           // engine C
int      g_cDone[2];  int g_cDay = -1; double g_asiaHi = 0, g_asiaLo = 0; bool g_asiaOk = false;
double   g_z2A[2], g_z2B[2], g_z2Ext[2]; int g_z2Left[2];      // engine Z2
datetime g_fracT[2]; double g_fracPx[2], g_fracRsi[2];          // fractal M5 truoc do
double   g_z3Px[2], g_z3Ext[2];     int g_z3Left[2];            // Z3 cho nen xac nhan
datetime g_z3T[2];

//+------------------------------------------------------------------+
int OnInit()
  {
   g_sym = _Symbol;
   if(StringFind(g_sym, "XAU") < 0)
     { Print("XAU1P: chi danh cho XAUUSD/XAUUSDm"); return INIT_PARAMETERS_INCORRECT; }
   if(InpRiskPct <= 0 || InpRiskPct > 1.0)
     { Print("XAU1P: InpRiskPct phai trong (0;1]"); return INIT_PARAMETERS_INCORRECT; }
   if(InpMode == MODE_TRADE && !TradeAllowedHere())
     { Print("XAU1P: TRADE chi duoc trong tester hoac tai khoan DEMO. Tai khoan that bi khoa o ban research."); return INIT_FAILED; }

   hATR5      = iATR(g_sym, PERIOD_M5, 14);
   hRSI5_14   = iRSI(g_sym, PERIOD_M5, 14, PRICE_CLOSE);
   hRSI5_6    = iRSI(g_sym, PERIOD_M5, 6, PRICE_CLOSE);
   hBB5       = iBands(g_sym, PERIOD_M5, 20, 0, 2.0, PRICE_CLOSE);
   hATR15     = iATR(g_sym, PERIOD_M15, 14);
   hRSI15_14  = iRSI(g_sym, PERIOD_M15, 14, PRICE_CLOSE);
   hEMA50_H1  = iMA(g_sym, PERIOD_H1, 50, 0, MODE_EMA, PRICE_CLOSE);
   hEMA200_H1 = iMA(g_sym, PERIOD_H1, 200, 0, MODE_EMA, PRICE_CLOSE);
   hADX_H1    = iADXWilder(g_sym, PERIOD_H1, 14);
   hATR_H1    = iATR(g_sym, PERIOD_H1, 14);
   if(hATR5 == INVALID_HANDLE || hRSI5_14 == INVALID_HANDLE || hRSI5_6 == INVALID_HANDLE || hBB5 == INVALID_HANDLE ||
      hATR15 == INVALID_HANDLE || hRSI15_14 == INVALID_HANDLE || hEMA50_H1 == INVALID_HANDLE ||
      hEMA200_H1 == INVALID_HANDLE || hADX_H1 == INVALID_HANDLE || hATR_H1 == INVALID_HANDLE)
     { Print("XAU1P: khong tao duoc indicator"); return INIT_FAILED; }

   g_trade.SetExpertMagicNumber(InpMagic);
   g_trade.SetDeviationInPoints(InpDeviationPts);
   g_trade.SetTypeFillingBySymbol(g_sym);

   g_log = FileOpen(InpLogFile, FILE_READ | FILE_WRITE | FILE_CSV | FILE_COMMON | FILE_SHARE_READ | FILE_ANSI, ';');
   if(g_log != INVALID_HANDLE)
     {
      FileSeek(g_log, 0, SEEK_END);
      if(FileTell(g_log) == 0)
         FileWrite(g_log, "server_time", "utc", "ver", "mode", "event", "engine", "side", "state", "bid", "ask",
                   "spread", "entry", "sl", "tp", "R_plan", "result_R", "reason");
     }
   g_newsOk = LoadNews();
   ResetStates();
   ZeroMemory(g_sh);
   Log("INIT", "", 0, "", 0, 0, 0, 0, StringFormat("mode=%d news=%s src=%s n=%d last=%s netting=%s", (int)InpMode,
       g_newsOk ? "ok" : "MISSING", g_newsSrc, ArraySize(g_news),
       ArraySize(g_news) > 0 ? TimeToString(g_news[ArraySize(g_news) - 1], TIME_DATE) : "-",
       IsNetting() ? "yes" : "no"));
   return INIT_SUCCEEDED;
  }

void OnDeinit(const int reason)
  {
   Log("DEINIT", "", 0, "", 0, 0, 0, 0, IntegerToString(reason));
   if(g_log != INVALID_HANDLE) FileClose(g_log);
   IndicatorRelease(hATR5); IndicatorRelease(hRSI5_14); IndicatorRelease(hRSI5_6); IndicatorRelease(hBB5);
   IndicatorRelease(hATR15); IndicatorRelease(hRSI15_14); IndicatorRelease(hEMA50_H1);
   IndicatorRelease(hEMA200_H1); IndicatorRelease(hADX_H1); IndicatorRelease(hATR_H1);
  }

//+------------------------------------------------------------------+
//| Tien ich                                                          |
//+------------------------------------------------------------------+
bool TradeAllowedHere()
  {
   if(MQLInfoInteger(MQL_TESTER) || MQLInfoInteger(MQL_OPTIMIZATION)) return true;
   return (AccountInfoInteger(ACCOUNT_TRADE_MODE) == ACCOUNT_TRADE_MODE_DEMO);
  }

bool IsNetting()
  { return (AccountInfoInteger(ACCOUNT_MARGIN_MODE) != ACCOUNT_MARGIN_MODE_RETAIL_HEDGING); }

int UtcOffsetSec()
  {
   if(MQLInfoInteger(MQL_TESTER)) return InpServerUtcOffH * 3600;
   long d = (long)(TimeTradeServer() - TimeGMT());
   return (int)(MathRound(d / 1800.0) * 1800);
  }

datetime NowUtc() { return (datetime)(TimeTradeServer() - UtcOffsetSec()); }

double Buf(int h, int buf, int shift)
  {
   double v[1];
   if(CopyBuffer(h, buf, shift, 1, v) != 1) return EMPTY_VALUE;
   return v[0];
  }

bool Ok(double v) { return (v != EMPTY_VALUE && MathIsValidNumber(v)); }

void ResetStates()
  {
   for(int k = 0; k < 2; k++)
     {
      g_fvgLeft[k] = 0; g_swLeft[k] = 0; g_cDone[k] = 0; g_z2Left[k] = 0; g_z3Left[k] = 0;
      g_fracT[k] = 0; g_fracPx[k] = 0; g_fracRsi[k] = 0;
     }
  }

string MarketState()
  {
   double adx = Buf(hADX_H1, 0, 1), e50 = Buf(hEMA50_H1, 0, 1), e200 = Buf(hEMA200_H1, 0, 1);
   if(!Ok(adx) || !Ok(e50) || !Ok(e200)) return "UNKNOWN";
   if(adx < 20) return "RANGE";
   return (e50 > e200) ? "UP" : "DOWN";
  }

void Log(string ev, string eng, int side, string state, double entry, double sl, double tp, double r,
         string reason, double resR = 0)
  {
   if(g_log == INVALID_HANDLE) return;
   double bid = SymbolInfoDouble(g_sym, SYMBOL_BID), ask = SymbolInfoDouble(g_sym, SYMBOL_ASK);
   FileWrite(g_log, TimeToString(TimeTradeServer(), TIME_DATE | TIME_SECONDS),
             TimeToString(NowUtc(), TIME_DATE | TIME_SECONDS), EA_VER, (InpMode == MODE_SHADOW ? "SHADOW" : "TRADE"),
             ev, eng, side, state, DoubleToString(bid, _Digits), DoubleToString(ask, _Digits),
             DoubleToString(ask - bid, _Digits), DoubleToString(entry, _Digits), DoubleToString(sl, _Digits),
             DoubleToString(tp, _Digits), DoubleToString(r, 2), DoubleToString(resR, 3), reason);
   FileFlush(g_log);
  }

//+------------------------------------------------------------------+
//| Tin tuc: file UTC, phat lai giong nhau trong tester va live       |
//+------------------------------------------------------------------+
bool LoadNews()
  {
   ArrayResize(g_news, 0);
   g_newsSrc = "none";
   int f = FileOpen(InpNewsFile, FILE_READ | FILE_TXT | FILE_ANSI | FILE_SHARE_READ);
   string src = "file";
   if(f == INVALID_HANDLE) { f = FileOpen(InpNewsFile, FILE_READ | FILE_TXT | FILE_ANSI | FILE_COMMON | FILE_SHARE_READ); src = "file_common"; }
   if(f != INVALID_HANDLE)
     {
      while(!FileIsEnding(f))
        {
         string s = FileReadString(f);
         StringTrimLeft(s); StringTrimRight(s);
         if(StringLen(s) < 16 || StringGetCharacter(s, 0) == '#') continue;
         AddNews(StringSubstr(s, 0, 16));
        }
      FileClose(f);
      if(ArraySize(g_news) > 0) g_newsSrc = src;
     }
   if(ArraySize(g_news) == 0 && InpNewsEmbedded)
     {
      for(int i = 0; i < ArraySize(g_newsEmb); i++) AddNews(g_newsEmb[i]);
      if(ArraySize(g_news) > 0) g_newsSrc = "embedded";
     }
   ArraySort(g_news);
   return ArraySize(g_news) > 0;
  }

void AddNews(string s)
  {
   datetime t = StringToTime(s);
   if(t <= 0) return;
   int n = ArraySize(g_news);
   ArrayResize(g_news, n + 1);
   g_news[n] = t;
  }

bool NewsBlocked(datetime utc)
  {
   for(int i = 0; i < ArraySize(g_news); i++)
     {
      if(g_news[i] - InpNewsBeforeMin * 60 <= utc && utc <= g_news[i] + InpNewsAfterMin * 60) return true;
      if(g_news[i] > utc + InpNewsBeforeMin * 60) break;
     }
   return false;
  }

//+------------------------------------------------------------------+
//| Lenh don: kiem vi the, lenh cho, lenh dang gui                   |
//+------------------------------------------------------------------+
bool HasOwnExposure(string &why)
  {
   if(InpMode == MODE_SHADOW && g_sh.active) { why = "SHADOW_POSITION"; return true; }
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong tk = PositionGetTicket(i);
      if(tk == 0 || PositionGetString(POSITION_SYMBOL) != g_sym) continue;
      if(PositionGetInteger(POSITION_MAGIC) == InpMagic) { why = "OWN_POSITION"; return true; }
      if(IsNetting()) { why = "NETTING_FOREIGN_POSITION"; return true; }   // netting: khong tron vi the
     }
   for(int i = OrdersTotal() - 1; i >= 0; i--)
     {
      ulong tk = OrderGetTicket(i);
      if(tk == 0) continue;
      if(OrderGetString(ORDER_SYMBOL) == g_sym && OrderGetInteger(ORDER_MAGIC) == InpMagic)
        { why = "OWN_PENDING"; return true; }
     }
   if(g_inflight)
     {
      if(TimeCurrent() - g_inflightAt <= InpInflightSec) { why = "INFLIGHT"; return true; }
      g_inflight = false;   // het han cho: lan quet vi the o tren da xac nhan khong co vi the
      Log("INFLIGHT_EXPIRED", "", 0, "", 0, 0, 0, 0, "no position found");
     }
   return false;
  }

void OnTradeTransaction(const MqlTradeTransaction &trans, const MqlTradeRequest &req, const MqlTradeResult &res)
  {
   if(trans.type == TRADE_TRANSACTION_DEAL_ADD && trans.symbol == g_sym)
     {
      if(HistoryDealSelect(trans.deal) && HistoryDealGetInteger(trans.deal, DEAL_MAGIC) == InpMagic)
        {
         g_inflight = false;
         long entry = HistoryDealGetInteger(trans.deal, DEAL_ENTRY);
         Log(entry == DEAL_ENTRY_IN ? "DEAL_IN" : "DEAL_OUT", "", 0, "", HistoryDealGetDouble(trans.deal, DEAL_PRICE),
             0, 0, 0, StringFormat("deal=%I64u profit=%.2f", trans.deal, HistoryDealGetDouble(trans.deal, DEAL_PROFIT)));
        }
     }
  }

//+------------------------------------------------------------------+
//| Khoi luong theo rui ro                                           |
//+------------------------------------------------------------------+
double LotsForRisk(int side, double entry, double sl, string &why)
  {
   double riskMoney = AccountInfoDouble(ACCOUNT_EQUITY) * InpRiskPct / 100.0;
   double pl = 0;
   ENUM_ORDER_TYPE ot = (side == 1) ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   if(!OrderCalcProfit(ot, g_sym, 1.0, entry, sl, pl) || pl >= 0) { why = "CALC_PROFIT_FAIL"; return 0; }
   double lossPerLot = -pl + InpCommissionLot;
   double step = SymbolInfoDouble(g_sym, SYMBOL_VOLUME_STEP);
   double vmin = SymbolInfoDouble(g_sym, SYMBOL_VOLUME_MIN), vmax = SymbolInfoDouble(g_sym, SYMBOL_VOLUME_MAX);
   double lots = MathFloor((riskMoney / lossPerLot) / step) * step;
   if(lots < vmin) { why = "RISK_BELOW_MIN_LOT"; return 0; }        // khong ep lot len
   lots = MathMin(lots, vmax);
   double margin = 0;
   if(!OrderCalcMargin(ot, g_sym, lots, entry, margin) || margin > AccountInfoDouble(ACCOUNT_MARGIN_FREE))
     { why = "MARGIN"; return 0; }
   return NormalizeDouble(lots, 2);
  }

//+------------------------------------------------------------------+
//| Vung S/R H1 tu fractal da xac nhan (Zumi chuyen the)             |
//+------------------------------------------------------------------+
void BuildZones()
  {
   ArrayResize(g_sup, 0); ArrayResize(g_res, 0);
   MqlRates r[];
   ArraySetAsSeries(r, true);
   if(CopyRates(g_sym, PERIOD_H1, 1, 125, r) < 125) return;
   double at = Buf(hATR_H1, 0, 1);
   if(!Ok(at)) return;
   double lows[], highs[];
   ArrayResize(lows, 0); ArrayResize(highs, 0);
   // r[0] = nen H1 vua dong. Fractal tai k can 2 nen ben phai (k-1, k-2) da dong.
   for(int k = 2; k <= 120 && k + 2 < 125; k++)
     {
      if(r[k].low < MathMin(r[k + 1].low, r[k + 2].low) && r[k].low <= MathMin(r[k - 1].low, r[k - 2].low))
        { int n = ArraySize(lows); ArrayResize(lows, n + 1); lows[n] = r[k].low; }
      if(r[k].high > MathMax(r[k + 1].high, r[k + 2].high) && r[k].high >= MathMax(r[k - 1].high, r[k - 2].high))
        { int n = ArraySize(highs); ArrayResize(highs, n + 1); highs[n] = r[k].high; }
     }
   Cluster(lows, 0.3 * at, 0.2 * at, g_sup);
   Cluster(highs, 0.3 * at, 0.2 * at, g_res);
  }

void Cluster(double &lv[], double tol, double minw, Zone &out[])
  {
   ArraySort(lv);
   int n = ArraySize(lv), i = 0;
   while(i < n)
     {
      int j = i;
      while(j + 1 < n && lv[j + 1] - lv[i] <= tol) j++;
      if(j - i + 1 >= 2)
        {
         double a = lv[i], b = lv[j];
         if(b - a < minw) { double m = (a + b) / 2; a = m - minw / 2; b = m + minw / 2; }
         int k = ArraySize(out); ArrayResize(out, k + 1);
         out[k].a = a; out[k].b = b; out[k].n = j - i + 1;
        }
      i = j + 1;
     }
  }

bool ZoneHit(int side, double px, double pad, double &a, double &b)
  {
   if(side == 1)
     { for(int i = 0; i < ArraySize(g_sup); i++) if(g_sup[i].a - pad <= px && px <= g_sup[i].b + pad) { a = g_sup[i].a; b = g_sup[i].b; return true; } }
   else
     { for(int i = 0; i < ArraySize(g_res); i++) if(g_res[i].a - pad <= px && px <= g_res[i].b + pad) { a = g_res[i].a; b = g_res[i].b; return true; } }
   return false;
  }

double NextTarget(int side, double entry)
  {
   double best = 0;
   if(side == 1)
     { for(int i = 0; i < ArraySize(g_res); i++) if(g_res[i].a > entry && (best == 0 || g_res[i].a < best)) best = g_res[i].a; }
   else
     { for(int i = 0; i < ArraySize(g_sup); i++) if(g_sup[i].b < entry && g_sup[i].b > best) best = g_sup[i].b; }
   return best;
  }

//+------------------------------------------------------------------+
//| Engine A: squeeze M5 (Keltner theo ma squeeze) + H1 EMA          |
//+------------------------------------------------------------------+
bool Keltner(MqlRates &r[], int s, double &up, double &lo)
  {
   if(s + 20 > ArraySize(r)) return false;
   double sm = 0, sh = 0, sl = 0;
   for(int k = s; k < s + 20; k++) { sm += (r[k].high + r[k].low + r[k].close) / 3; sh += r[k].high; sl += r[k].low; }
   double mid = sm / 20, rng = (sh - sl) / 20;
   up = mid + 1.5 * rng; lo = mid - 1.5 * rng;
   return true;
  }

void EngineA(MqlRates &r[], Cand &c[])
  {
   double ku1, kl1, ku2, kl2;
   if(!Keltner(r, 0, ku1, kl1) || !Keltner(r, 1, ku2, kl2)) return;
   double bu1 = Buf(hBB5, 1, 1), bl1 = Buf(hBB5, 2, 1), bu2 = Buf(hBB5, 1, 2), bl2 = Buf(hBB5, 2, 2);
   double at = Buf(hATR5, 0, 1), e50 = Buf(hEMA50_H1, 0, 1), e200 = Buf(hEMA200_H1, 0, 1);
   if(!Ok(bu1) || !Ok(bu2) || !Ok(at) || !Ok(e50) || !Ok(e200)) return;
   bool sq2 = (bu2 < ku2 && bl2 > kl2);
   bool rel = sq2 && (bu1 >= ku1 || bl1 <= kl1);
   if(!rel) return;
   double hh = r[1].high, ll = r[1].low;
   for(int k = 2; k <= 5; k++) { hh = MathMax(hh, r[k].high); ll = MathMin(ll, r[k].low); }
   bool up = e50 > e200;
   if(up && r[0].close > hh && r[0].close > r[0].open) Push(c, "A", 1, r[0].close - 1.5 * at, 2.0, 0, 12 * 5, "release");
   if(!up && r[0].close < ll && r[0].close < r[0].open) Push(c, "A", -1, r[0].close + 1.5 * at, 2.0, 0, 12 * 5, "release");
  }

//+------------------------------------------------------------------+
//| Engine B: FVG M15 -> retest M5 trong 8 nen                        |
//+------------------------------------------------------------------+
void EngineB_OnM15()
  {
   MqlRates q[];
   ArraySetAsSeries(q, true);
   if(CopyRates(g_sym, PERIOD_M15, 1, 3, q) < 3) return;
   double at = Buf(hATR15, 0, 1), e50 = Buf(hEMA50_H1, 0, 1), e200 = Buf(hEMA200_H1, 0, 1);
   if(!Ok(at) || !Ok(e50) || !Ok(e200)) return;
   bool up = e50 > e200;
   if(up && q[0].low > q[2].high && q[0].low - q[2].high >= 0.1 * at)
     { g_fvgTop[0] = q[0].low; g_fvgBot[0] = q[2].high; g_fvgLeft[0] = 8; }
   if(!up && q[0].high < q[2].low && q[2].low - q[0].high >= 0.1 * at)
     { g_fvgTop[1] = q[2].low; g_fvgBot[1] = q[0].high; g_fvgLeft[1] = 8; }
  }

void EngineB_OnM5(MqlRates &r[], Cand &c[])
  {
   double at = Buf(hATR5, 0, 1);
   if(!Ok(at)) return;
   if(g_fvgLeft[0] > 0)
     {
      g_fvgLeft[0]--;
      if(r[0].close < g_fvgBot[0]) g_fvgLeft[0] = 0;
      else if(r[0].low <= g_fvgTop[0] && r[0].close > g_fvgTop[0])
        { Push(c, "B", 1, g_fvgBot[0] - 0.2 * at, 1.5, 0, 18 * 5, "fvg retest"); g_fvgLeft[0] = 0; }
     }
   if(g_fvgLeft[1] > 0)
     {
      g_fvgLeft[1]--;
      if(r[0].close > g_fvgTop[1]) g_fvgLeft[1] = 0;
      else if(r[0].high >= g_fvgBot[1] && r[0].close < g_fvgBot[1])
        { Push(c, "B", -1, g_fvgTop[1] + 0.2 * at, 1.5, 0, 18 * 5, "fvg retest"); g_fvgLeft[1] = 0; }
     }
  }

//+------------------------------------------------------------------+
//| Engine C: quet bien phien A (00-07 UTC) trong 07-12 UTC          |
//+------------------------------------------------------------------+
void EngineC_OnM5(MqlRates &r[], Cand &c[])
  {
   int off = UtcOffsetSec();
   datetime closeUtc = (datetime)(r[0].time + PeriodSeconds(PERIOD_M5) - off);
   datetime openUtc  = (datetime)(r[0].time - off);
   MqlDateTime du; TimeToStruct(openUtc, du);
   int day = du.year * 1000 + du.day_of_year;
   if(day != g_cDay)
     { g_cDay = day; g_asiaOk = false; g_cDone[0] = g_cDone[1] = 0; g_swLeft[0] = g_swLeft[1] = 0; }
   if(du.hour < 7 || du.hour >= 12) { g_swLeft[0] = g_swLeft[1] = 0; return; }
   if(!g_asiaOk)
     {
      // vung A: nen M15 da dong co gio mo 00:00-06:45 UTC hom nay; can >= 20 nen
      datetime dayStartSrv = (datetime)((openUtc / 86400) * 86400 + off);
      MqlRates q[];
      int n = CopyRates(g_sym, PERIOD_M15, dayStartSrv, dayStartSrv + 7 * 3600 - 1, q);
      if(n < 20) return;
      g_asiaHi = q[0].high; g_asiaLo = q[0].low;
      for(int k = 1; k < n; k++) { g_asiaHi = MathMax(g_asiaHi, q[k].high); g_asiaLo = MathMin(g_asiaLo, q[k].low); }
      g_asiaOk = true;
     }
   double at = Buf(hATR5, 0, 1), rs1 = Buf(hRSI5_14, 0, 1), rs2 = Buf(hRSI5_14, 0, 2);
   if(!Ok(at) || !Ok(rs1) || !Ok(rs2)) return;
   // 1) kiem nen xac nhan cho cac lan quet dang cho (toi da 3 nen sau nen quet)
   if(g_swLeft[0] > 0 && !g_cDone[0])
     {
      g_swLeft[0]--;
      if(rs2 < 35 && rs1 >= 35 && r[0].close > g_swHi[0])
        { Push(c, "C", 1, g_swLo[0] - 0.2 * at, 1.5, 0, 12 * 5, "asia sweep low"); g_cDone[0] = 1; g_swLeft[0] = 0; }
     }
   if(g_swLeft[1] > 0 && !g_cDone[1])
     {
      g_swLeft[1]--;
      if(rs2 > 65 && rs1 <= 65 && r[0].close < g_swLo[1])
        { Push(c, "C", -1, g_swHi[1] + 0.2 * at, 1.5, 0, 12 * 5, "asia sweep high"); g_cDone[1] = 1; g_swLeft[1] = 0; }
     }
   // 2) nen vua dong co phai nen quet moi
   if(!g_cDone[0] && g_swLeft[0] == 0 && r[0].low < g_asiaLo - 0.1 * at && r[0].close > g_asiaLo)
     { g_swHi[0] = r[0].high; g_swLo[0] = r[0].low; g_swLeft[0] = 3; }
   if(!g_cDone[1] && g_swLeft[1] == 0 && r[0].high > g_asiaHi + 0.1 * at && r[0].close < g_asiaHi)
     { g_swHi[1] = r[0].high; g_swLo[1] = r[0].low; g_swLeft[1] = 3; }
  }

//+------------------------------------------------------------------+
//| Engine D: RSI-BB M5 khi H1 ADX<20                                 |
//+------------------------------------------------------------------+
void EngineD(MqlRates &r[], Cand &c[])
  {
   double adx = Buf(hADX_H1, 0, 1), at = Buf(hATR5, 0, 1), rs1 = Buf(hRSI5_14, 0, 1), rs2 = Buf(hRSI5_14, 0, 2);
   if(!Ok(adx) || adx >= 20 || !Ok(at) || !Ok(rs1) || !Ok(rs2)) return;
   double bu[5], bl[5];
   for(int k = 1; k <= 4; k++) { bu[k] = Buf(hBB5, 1, k); bl[k] = Buf(hBB5, 2, k); if(!Ok(bu[k]) || !Ok(bl[k])) return; }
   bool outLo = false, outHi = false;
   for(int k = 2; k <= 4; k++) { if(r[k - 1].close < bl[k]) outLo = true; if(r[k - 1].close > bu[k]) outHi = true; }
   if(outLo && r[0].close > bl[1] && rs2 < 35 && rs1 >= 35)
      Push(c, "D", 1, r[0].close - 1.5 * at, 1.5, 0, 12 * 5, "bb re-entry");
   else if(outHi && r[0].close < bu[1] && rs2 > 65 && rs1 <= 65)
      Push(c, "D", -1, r[0].close + 1.5 * at, 1.5, 0, 12 * 5, "bb re-entry");
  }

//+------------------------------------------------------------------+
//| Engine Z2: Zumi PP2 chuyen the (RSI14 M15 + vung H1 + nen xac nhan)|
//+------------------------------------------------------------------+
void EngineZ2_OnM15(Cand &c[])
  {
   MqlRates q[];
   ArraySetAsSeries(q, true);
   if(CopyRates(g_sym, PERIOD_M15, 1, 4, q) < 4) return;
   double rs = Buf(hRSI15_14, 0, 1), at = Buf(hATR15, 0, 1);
   if(!Ok(rs) || !Ok(at)) return;
   for(int k = 0; k < 2; k++)
     {
      int side = (k == 0) ? 1 : -1;
      if(g_z2Left[k] == 0)
        {
         double a, b;
         bool arm = (side == 1) ? (rs <= 30 && ZoneHit(1, q[0].low, 0, a, b)) : (rs >= 70 && ZoneHit(-1, q[0].high, 0, a, b));
         if(arm) { g_z2A[k] = a; g_z2B[k] = b; g_z2Left[k] = 4; g_z2Ext[k] = (side == 1) ? q[0].low : q[0].high; }
        }
      if(g_z2Left[k] > 0)
        {
         g_z2Ext[k] = (side == 1) ? MathMin(g_z2Ext[k], q[0].low) : MathMax(g_z2Ext[k], q[0].high);
         bool conf = (side == 1) ? (q[0].close > q[0].open && q[0].close > g_z2B[k])
                                 : (q[0].close < q[0].open && q[0].close < g_z2A[k]);
         g_z2Left[k]--;
         if(conf)
           {
            double sl = (side == 1) ? MathMin(g_z2A[k], g_z2Ext[k]) - 0.1 * at : MathMax(g_z2B[k], g_z2Ext[k]) + 0.1 * at;
            double tgt = NextTarget(side, q[0].close);
            Push(c, "Z2", side, sl, tgt > 0 ? 0 : 1.5, tgt, 32 * 15, "pp2");
            g_z2Left[k] = 0;
           }
        }
     }
  }

//+------------------------------------------------------------------+
//| Engine Z3: Zumi PP3 chuyen the (RSI6 + phan ky fractal M5 + vung) |
//+------------------------------------------------------------------+
void EngineZ3_OnM5(MqlRates &r[], Cand &c[])
  {
   double at = Buf(hATR5, 0, 1), atH = Buf(hATR_H1, 0, 1);
   if(!Ok(at) || !Ok(atH)) return;
   // 1) nen xac nhan cho fractal da biet
   for(int k = 0; k < 2; k++)
     {
      if(g_z3Left[k] <= 0) continue;
      int side = (k == 0) ? 1 : -1;
      g_z3Left[k]--;
      bool conf = (side == 1) ? (r[0].close > r[0].open && r[0].close > g_z3Ext[k])
                              : (r[0].close < r[0].open && r[0].close < g_z3Ext[k]);
      if(conf)
        {
         double sl = (side == 1) ? g_z3Px[k] - 0.2 * at : g_z3Px[k] + 0.2 * at;
         double tgt = NextTarget(side, r[0].close);
         Push(c, "Z3", side, sl, tgt > 0 ? 0 : 1.5, tgt, 36 * 5, "pp3 divergence");
         g_z3Left[k] = 0;
        }
     }
   // 2) fractal moi tai r[2] (2 nen phai r[1], r[0] da dong)
   if(ArraySize(r) < 5) return;
   double r6[];
   ArraySetAsSeries(r6, true);
   if(CopyBuffer(hRSI5_6, 0, 1, 5, r6) < 5) return;
   for(int k = 0; k < 2; k++)
     {
      int side = (k == 0) ? 1 : -1;
      bool frac = (side == 1)
                  ? (r[2].low < MathMin(r[3].low, r[4].low) && r[2].low <= MathMin(r[1].low, r[0].low))
                  : (r[2].high > MathMax(r[3].high, r[4].high) && r[2].high >= MathMax(r[1].high, r[0].high));
      if(!frac) continue;
      double px = (side == 1) ? r[2].low : r[2].high;
      double rsiF = r6[2];
      double ext = (side == 1) ? MathMin(r6[1], MathMin(r6[2], r6[3])) : MathMax(r6[1], MathMax(r6[2], r6[3]));
      datetime prevT = g_fracT[k];
      double prevPx = g_fracPx[k], prevRsi = g_fracRsi[k];
      g_fracT[k] = r[2].time; g_fracPx[k] = px; g_fracRsi[k] = rsiF;
      if(prevT == 0) continue;
      int bars = (int)((r[2].time - prevT) / PeriodSeconds(PERIOD_M5));
      if(bars < 5 || bars > 40) continue;
      bool div = (side == 1) ? (px < prevPx && rsiF > prevRsi) : (px > prevPx && rsiF < prevRsi);
      bool extOk = (side == 1) ? (ext <= 20) : (ext >= 79);
      double a, b;
      if(!div || !extOk || !ZoneHit(side, px, 0.2 * atH, a, b)) continue;
      g_z3Px[k] = px; g_z3Ext[k] = (side == 1) ? r[2].high : r[2].low; g_z3Left[k] = 3; g_z3T[k] = r[2].time;
     }
  }

//+------------------------------------------------------------------+
//| Ung vien + dieu phoi                                              |
//+------------------------------------------------------------------+
void Push(Cand &c[], string eng, int side, double sl, double tpR, double tpPx, int timeoutMin, string note)
  {
   int n = ArraySize(c);
   ArrayResize(c, n + 1);
   c[n].engine = eng; c[n].side = side; c[n].sl = sl; c[n].tp_r = tpR; c[n].tp_price = tpPx;
   c[n].timeout_min = timeoutMin; c[n].note = note;
  }

//+------------------------------------------------------------------+
//| Engine V13: Zumi V13.0 PP3-Don Gian 4 diem tren M5 (PREREG_R2/R3) |
//| Diem = dinh/day RSI6 (rsi[t-1] > rsi[t-2] va > rsi[t]) cham 75/25. |
//| Short: RSI thap dan, gia khong thap hon; Long doi xung. Cho 15    |
//| nen moi buoc. Ban o diem 4. SL 4.5xATR14 M5, TP 0.45xATR (R3).    |
//+------------------------------------------------------------------+
int    v13Stage[2]  = {0, 0};      // [0] long, [1] short
double v13BaseR[2]  = {0, 0};
double v13BaseP[2]  = {0, 0};
datetime v13BaseT[2] = {0, 0};

void EngineV13_OnM5(MqlRates &r[], Cand &c[])
  {
   double r0 = Buf(hRSI5_6, 0, 1), r1 = Buf(hRSI5_6, 0, 2), r2 = Buf(hRSI5_6, 0, 3), at = Buf(hATR5, 0, 1);
   if(!Ok(r0) || !Ok(r1) || !Ok(r2) || !Ok(at) || at <= 0) return;
   for(int k = 0; k < 2; k++)
     {
      int side = (k == 0) ? 1 : -1;
      bool ext = (side == -1) ? (r1 > r2 && r1 > r0 && r1 >= 75.0) : (r1 < r2 && r1 < r0 && r1 <= 25.0);
      double price = (side == -1) ? r[1].high : r[1].low;
      if(ext)
        {
         if(v13Stage[k] == 0)
           { v13Stage[k] = 1; v13BaseR[k] = r1; v13BaseP[k] = price; v13BaseT[k] = r[1].time; }
         else
           {
            bool good = (side == -1) ? (r1 < v13BaseR[k] && price >= v13BaseP[k]) : (r1 > v13BaseR[k] && price <= v13BaseP[k]);
            if(good && v13Stage[k] == 3)
              {
               Push(c, "V13", side, r[0].close - side * 4.5 * at, 0.1, 0, 48 * 5, "pp3_4diem");
               v13Stage[k] = 0;
              }
            else if(good)
              { v13Stage[k]++; v13BaseR[k] = r1; v13BaseP[k] = price; v13BaseT[k] = r[1].time; }
            else
              { v13BaseR[k] = r1; v13BaseP[k] = price; v13BaseT[k] = r[1].time; }
           }
        }
      if(v13Stage[k] >= 1 && r[0].time - v13BaseT[k] > 15 * PeriodSeconds(PERIOD_M5))
         v13Stage[k] = 0;
     }
  }

bool EngineOn(string e)
  {
   if(e == "A") return InpEngA;
   if(e == "B") return InpEngB;
   if(e == "C") return InpEngC;
   if(e == "D") return InpEngD;
   if(e == "Z2") return InpEngZ2;
   if(e == "Z3") return InpEngZ3;
   if(e == "V13") return InpEngV13;
   return false;
  }

int Rank(string e)
  {
   string p[];
   int n = StringSplit(PRIORITY, ',', p);
   for(int i = 0; i < n; i++) if(p[i] == e) return i;
   return 99;
  }

void Coordinate(Cand &c[])
  {
   int n = ArraySize(c);
   if(n == 0) return;
   string state = MarketState();
   // thu tu theo uu tien co dinh
   int order[];
   ArrayResize(order, n);
   for(int i = 0; i < n; i++) order[i] = i;
   for(int i = 0; i < n; i++)
      for(int j = i + 1; j < n; j++)
         if(Rank(c[order[j]].engine) < Rank(c[order[i]].engine)) { int t = order[i]; order[i] = order[j]; order[j] = t; }
   bool taken = false;
   for(int ii = 0; ii < n; ii++)
     {
      Cand x = c[order[ii]];
      string why = "";
      double bid = SymbolInfoDouble(g_sym, SYMBOL_BID), ask = SymbolInfoDouble(g_sym, SYMBOL_ASK);
      double entry = (x.side == 1) ? ask : bid;
      double risk = (x.side == 1) ? entry - x.sl : x.sl - entry;
      double tp = (x.tp_price > 0) ? x.tp_price : entry + x.side * x.tp_r * risk;
      double rr = (risk > 0) ? ((x.side == 1) ? (tp - entry) : (entry - tp)) / risk : 0;
      if(!EngineOn(x.engine))                         why = "ENGINE_OFF";
      else if(taken)                                  why = "LOWER_PRIORITY";
      else if(risk <= 0)                              why = "SL_WRONG_SIDE";
      else if(x.tp_price > 0 && rr < 1.0)             why = "RR_LT_1";
      else if(ask - bid > InpMaxSpreadUsd)            why = "SPREAD";
      else if(!g_newsOk && InpNewsRequired)           why = "NEWS_FILE_MISSING";
      else if(NewsBlocked(NowUtc()))                  why = "NEWS_WINDOW";
      else if(!MarketOpenNow())                       why = "MARKET_CLOSED";
      else if(DailyStopHit())                         why = "DAILY_STOP";
      else if(HasOwnExposure(why))                    { /* why da gan */ }
      else if(!StopsOk(x.side, entry, x.sl, tp))      why = "STOPS_LEVEL";
      if(why != "")
        { Log("CAND_REJECT", x.engine, x.side, state, entry, x.sl, tp, rr, why + " | " + x.note); continue; }
      Log("CAND_SELECT", x.engine, x.side, state, entry, x.sl, tp, rr, x.note);
      if(Execute(x, entry, tp, state)) taken = true;
     }
  }

bool StopsOk(int side, double entry, double sl, double tp)
  {
   double pt = SymbolInfoDouble(g_sym, SYMBOL_POINT);
   double lvl = (double)SymbolInfoInteger(g_sym, SYMBOL_TRADE_STOPS_LEVEL) * pt;
   double bid = SymbolInfoDouble(g_sym, SYMBOL_BID), ask = SymbolInfoDouble(g_sym, SYMBOL_ASK);
   if(side == 1) return (bid - sl > lvl && tp - bid > lvl);
   return (sl - ask > lvl && ask - tp > lvl);
  }

bool DailyStopHit()
  {
   MqlDateTime d; TimeToStruct(TimeTradeServer(), d);
   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   if(d.day_of_year != g_day) { g_day = d.day_of_year; g_dayStartEq = eq; }
   if(InpMode == MODE_SHADOW) return false;   // shadow khong dung von that
   return (g_dayStartEq > 0 && eq <= g_dayStartEq * (1 - InpDailyStopPct / 100.0));
  }

bool Execute(Cand &x, double entry, double tp, string state)
  {
   int dg = (int)SymbolInfoInteger(g_sym, SYMBOL_DIGITS);
   double sl = NormalizeDouble(x.sl, dg);
   tp = NormalizeDouble(tp, dg);
   double risk = MathAbs(entry - sl);
   if(InpMode == MODE_SHADOW)
     {
      g_sh.active = true; g_sh.engine = x.engine; g_sh.side = x.side; g_sh.entry = entry; g_sh.sl = sl; g_sh.tp = tp;
      g_sh.risk = risk; g_sh.t_open = TimeCurrent(); g_sh.timeout_min = x.timeout_min;
      Log("SHADOW_OPEN", x.engine, x.side, state, entry, sl, tp, MathAbs(tp - entry) / risk, x.note);
      return true;
     }
   string why = "";
   double lots = LotsForRisk(x.side, entry, sl, why);
   if(lots <= 0) { Log("CAND_REJECT", x.engine, x.side, state, entry, sl, tp, 0, why); return false; }
   string cm = StringFormat("%s|%s|%d", EA_TAG, x.engine, x.timeout_min);
   MqlTradeRequest rq; MqlTradeCheckResult ck;
   ZeroMemory(rq); ZeroMemory(ck);
   rq.action = TRADE_ACTION_DEAL; rq.symbol = g_sym; rq.volume = lots; rq.magic = InpMagic;
   rq.type = (x.side == 1) ? ORDER_TYPE_BUY : ORDER_TYPE_SELL; rq.price = entry; rq.sl = sl; rq.tp = tp;
   rq.deviation = InpDeviationPts; rq.comment = cm;
   rq.type_filling = (ENUM_ORDER_TYPE_FILLING)g_trade.RequestTypeFilling();
   if(!OrderCheck(rq, ck))
     { Log("CAND_REJECT", x.engine, x.side, state, entry, sl, tp, 0, StringFormat("ORDERCHECK %d %s", ck.retcode, ck.comment)); return false; }
   g_inflight = true; g_inflightAt = TimeCurrent();
   bool sent = (x.side == 1) ? g_trade.Buy(lots, g_sym, 0, sl, tp, cm) : g_trade.Sell(lots, g_sym, 0, sl, tp, cm);
   uint rc = g_trade.ResultRetcode();
   if(!sent || (rc != TRADE_RETCODE_DONE && rc != TRADE_RETCODE_PLACED && rc != TRADE_RETCODE_DONE_PARTIAL))
     {
      Log("SEND_FAIL", x.engine, x.side, state, entry, sl, tp, 0, StringFormat("retcode=%u %s", rc, g_trade.ResultComment()));
      // khong xoa g_inflight ngay: neu broker da khop ma phan hoi tre, HasOwnExposure se thay vi the
      return false;
     }
   Log("SEND_OK", x.engine, x.side, state, g_trade.ResultPrice(), sl, tp, MathAbs(tp - entry) / risk,
       StringFormat("lots=%.2f order=%I64u deal=%I64u", lots, g_trade.ResultOrder(), g_trade.ResultDeal()));
   return true;
  }

//+------------------------------------------------------------------+
//| Quan ly: het han theo thoi gian, lenh ao                          |
//+------------------------------------------------------------------+
datetime g_closeRetryAt = 0;   // v003: khong thu dong lai lien tuc khi thi truong dong
ulong    g_lastFailTk   = 0;

bool MarketOpenNow()
  {
   MqlDateTime d;
   TimeToStruct(TimeTradeServer(), d);
   int sec = d.hour * 3600 + d.min * 60 + d.sec;
   datetime from, to;
   for(uint k = 0; SymbolInfoSessionTrade(g_sym, (ENUM_DAY_OF_WEEK)d.day_of_week, k, from, to); k++)
      if(sec >= (int)from && sec < (int)to) return true;
   return false;
  }

void ManageTimeouts()
  {
   if(TimeCurrent() < g_closeRetryAt) return;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
     {
      ulong tk = PositionGetTicket(i);
      if(tk == 0 || PositionGetString(POSITION_SYMBOL) != g_sym || PositionGetInteger(POSITION_MAGIC) != InpMagic) continue;
      string p[];
      if(StringSplit(PositionGetString(POSITION_COMMENT), '|', p) < 3) continue;   // khong doc duoc -> giu SL/TP broker
      int tmin = (int)StringToInteger(p[2]);
      datetime t0 = (datetime)PositionGetInteger(POSITION_TIME);
      if(tmin > 0 && TimeCurrent() - t0 >= tmin * 60)
        {
         if(!MarketOpenNow()) continue;               // cho phien mo, SL/TP broker van bao ve
         bool ok = g_trade.PositionClose(tk, InpDeviationPts);
         if(ok)
            Log("TIMEOUT_CLOSE", p[1], 0, "", 0, 0, 0, 0, StringFormat("ticket=%I64u rc=%u", tk, g_trade.ResultRetcode()));
         else
           {
            g_closeRetryAt = TimeCurrent() + 60;      // thu lai sau 60 giay
            if(tk != g_lastFailTk)                    // moi ticket chi ghi 1 dong loi
               Log("TIMEOUT_CLOSE_FAIL", p[1], 0, "", 0, 0, 0, 0, StringFormat("ticket=%I64u rc=%u", tk, g_trade.ResultRetcode()));
            g_lastFailTk = tk;
           }
        }
     }
  }

void ManageShadow()
  {
   if(!g_sh.active) return;
   double bid = SymbolInfoDouble(g_sym, SYMBOL_BID), ask = SymbolInfoDouble(g_sym, SYMBOL_ASK);
   double px = (g_sh.side == 1) ? bid : ask;
   string why = "";
   if(g_sh.side == 1) { if(bid <= g_sh.sl) why = "SL"; else if(bid >= g_sh.tp) why = "TP"; }
   else               { if(ask >= g_sh.sl) why = "SL"; else if(ask <= g_sh.tp) why = "TP"; }
   if(why == "" && TimeCurrent() - g_sh.t_open >= g_sh.timeout_min * 60) why = "TIMEOUT";
   if(why == "") return;
   double R = g_sh.side * (px - g_sh.entry) / g_sh.risk;
   Log("SHADOW_CLOSE", g_sh.engine, g_sh.side, "", g_sh.entry, g_sh.sl, g_sh.tp, 0, why, R);
   g_sh.active = false;
  }

//+------------------------------------------------------------------+
void OnTick()
  {
   ManageShadow();
   if(InpMode == MODE_TRADE) ManageTimeouts();

   datetime tM5 = iTime(g_sym, PERIOD_M5, 0), tM15 = iTime(g_sym, PERIOD_M15, 0), tH1 = iTime(g_sym, PERIOD_H1, 0);
   if(tM5 == 0 || tM15 == 0 || tH1 == 0) return;    // thieu du lieu -> khong lam gi (UNKNOWN)
   Cand c[];
   ArrayResize(c, 0);
   if(tH1 != g_lastH1) { g_lastH1 = tH1; BuildZones(); }
   // M5 truoc M15: FVG vua xac nhan chi duoc retest tu nen M5 KE TIEP (giong mo phong)
   if(tM5 != g_lastM5)
     {
      g_lastM5 = tM5;
      MqlRates r[];
      ArraySetAsSeries(r, true);
      if(CopyRates(g_sym, PERIOD_M5, 1, 30, r) == 30)   // r[0] = nen M5 vua dong
        {
         EngineA(r, c);
         EngineB_OnM5(r, c);
         EngineC_OnM5(r, c);
         EngineD(r, c);
         EngineZ3_OnM5(r, c);
         EngineV13_OnM5(r, c);
        }
     }
   if(tM15 != g_lastM15)
     {
      g_lastM15 = tM15;
      EngineB_OnM15();
      EngineZ2_OnM15(c);
     }
   Coordinate(c);
  }
//+------------------------------------------------------------------+
