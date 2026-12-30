# Cặp kiểm · G3a

@k là bước thứ k đếm từ 1. Giá trị từng trường được tra ở /cases theo case_id. Dấu ↔ so hai lần chạy trên hai bản mở đầu độc lập. Cùng mã trong hai lần chạy không phải phát lại. Các mục ghi “dẫn xuất” liệt kê mọi trường phụ thuộc trong ma_tran.json.

| Cặp | Quy tắc | Nhánh và bước | Đầu vào độc lập | Dấu hiệu phân biệt |
|---|---|---|---|---|
| P001 | S01 | SCA001 ↔ SCA002 @2 | /steps/1/input/price | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P002 | S01 | SCA001 ↔ SCA003 @2 | /steps/1/input/price | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P003 | S01 | SCA001 ↔ SCA004 @2 | /steps/1/input/price | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P004 | S01 | SCA001 ↔ SCA005 @2 | /steps/1/input/price | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P005 | S01 | SCA001 ↔ SCA006 @2 | /steps/1/input/price | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P006 | S01 | SCA001 ↔ SCA007 @2 | /steps/1/input/price | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P007 | S01 | SCA001 ↔ SCA008 @2 | /steps/1/input/price | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P008 | S01 | SCA001 ↔ SCA009 @2 | /steps/1/input/price | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P009 | S01 | SCA001 ↔ SCA010 @2 | /steps/1/input/price | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P010 | S01 | SCA001 ↔ SCA011 @2 | /steps/1/input/price | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P011 | S01 | SCA001 ↔ SCA012 @2 | /steps/1/input/price | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P012 | S01 | SCA001 ↔ SCA013 @2 | /steps/1/input/price | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P013 | S01 | SCA001 ↔ SCA014 @2 | /steps/1/input/price | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P014 | S01 | SCA001 ↔ SCA015 @2 | /steps/1/input/price | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P015 | S01 | SCA001 ↔ SCA016 @2 | /steps/1/input/price | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P016 | S01 | SCA001 ↔ SCA017 @2 | /steps/1/input/price | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P017 | S01 | SCA018 ↔ SCA019 @1 | /steps/0/input/message/limit_price | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P018 | S02 | SCA001 ↔ SCA020 @2 | /steps/1/input/qty | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P019 | S02 | SCA001 ↔ SCA021 @2 | /steps/1/input/qty | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P020 | S02 | SCA001 ↔ SCA022 @2 | /steps/1/input/qty | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P021 | S02 | SCA001 ↔ SCA023 @2 | /steps/1/input/qty | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P022 | S02 | SCA018 ↔ SCA024 @1 | /steps/0/input/message/required_qty | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P023 | S03 | SCA001 ↔ SCA025 @2 | /steps/1/input/qty | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P024 | S03 | SCA001 ↔ SCA026 @2 | /steps/1/input/qty | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P025 | S03 | SCA018 ↔ SCA027 @1 | /steps/0/input/message/qty | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P026 | S04 | SCA001 ↔ SCA028 @2 | /steps/1/input/qty | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P027 | S04 | SCA018 ↔ SCA029 @1 | /steps/0/input/message/qty | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P028 | S05 | SCA001 ↔ SCA030 @2 | /steps/1/input/price | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P029 | S05 | SCA018 ↔ SCA031 @1 | /steps/0/input/message/limit_price | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P030 | S06 | SCA001 ↔ SCA032 @2 | /steps/1/input/matched_at | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P031 | S06 | SCA001 ↔ SCA033 @2 | /steps/1/input/matched_at | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P032 | S06 | SCA001 ↔ SCA034 @2 | /steps/1/input/matched_at | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P033 | S06 | SCA001 ↔ SCA035 @2 | /steps/1/input/matched_at | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P034 | S06 | SCA001 ↔ SCA036 @2 | /steps/1/input/matched_at | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P035 | S06 | SCA037 ↔ SCA038 @1 | /steps/0/input/through | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P036 | S07 | SCA039 ↔ SCA040 @3 | /steps/2/event_id | /receipt/reason |
| P037 | S07 | SCA039 ↔ SCA041 @3 | /steps/2/input/price | /receipt/reason, /receipt/verdict |
| P038 | S08 | SCA041 ↔ SCA042 @3 | /steps/2/event_id | /receipt/reason |
| P039 | S08 | SCA001 ↔ SCA043 @2 | /steps/1/event_id | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P040 | S08 | SCA018 ↔ SCA044 @1 | /steps/0/event_id | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P041 | S09 | SCA018 ↔ SCA044 @1 | /steps/0/event_id | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P042 | S09 | SCA018 ↔ SCA045 @1 | /steps/0/event_id | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P043 | S09 | SCA018 ↔ SCA046 @1 | /steps/0/event_id | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P044 | S10, S117 | SCA047 ↔ SCA048 @4 | /steps/3/event_id | /receipt/head |
| P045 | S10, S117 | SCA049 ↔ SCA050 @3 | /steps/2/event_id | /receipt/head |
| P046 | S10 | SCA051 ↔ SCA052 @1 | /steps/0/event_id | /receipt/head |
| P047 | S11, S78 | SCA053 ↔ SCA054 @4 | /steps/2/input/fills | /after/C, /after/P, /after/Qb, /after/Qs, /after/S |
| P048 | S12 | SCA055 ↔ SCA056 @2 | /steps/1/event_id | /receipt/reason |
| P049 | S12 | SCA055 ↔ SCA057 @2 | /steps/1/input/message/state_ref | /receipt/reason, /receipt/verdict |
| P050 | S13 | SCA055 ↔ SCA058 @2 | /steps/1/input/message/plan_id | /receipt/reason, /receipt/verdict |
| P051 | S13 | SCA055 ↔ SCA059 @2 | /steps/1/input/message/qty | /receipt/reason, /receipt/verdict |
| P052 | S14 | SCA018 ↔ SCA060 @1 | /steps/0/input/message/decision_id | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P053 | S15 | SCA018 ↔ SCA061 @1 | /steps/0/input/message/history_id | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P054 | S16 | SCA018 ↔ SCA062 @1 | /steps/0/input/message/branch_id | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P055 | S17 | SCA018 ↔ SCA063 @1 | /steps/0/input/message/intent_id | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P056 | S18 | SCA018 ↔ SCA064 @1 | /steps/0/input/message/plan_id | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P057 | S19 | SCA018 ↔ SCA065 @1 | /steps/0/input/message/rule_id | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P058 | S20 | SCA018 ↔ SCA066 @1 | /steps/0/input/message/price_ref | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P059 | S21 | SCA018 ↔ SCA067 @1 | /steps/0/input/message/cutoff | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P060 | S22 | SCA018 ↔ SCA068 @1 | /steps/0/input/message/expires_at | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P061 | S23 | SCA069 ↔ SCA070 @1 | /steps/0/at | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P062 | S24 | SCA018 ↔ SCA071 @1 | /steps/0/input/message/state_ref | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P063 | S25 | SCA072 ↔ SCA073 @3 | /steps/1/input/qty | /after/NAV, /after/P, /after/Q, /after/Qb, /after/cash_available |
| P064 | S26 | SCA018 ↔ SCA074 @1 | /q07_decisions/0/buy | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P065 | S27 | SCA018 ↔ SCA075 @1 | /steps/0/input/message/qty | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P066 | S27 | SCA076 ↔ SCA077 @1 | /steps/0/input/message/qty | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq |
| P067 | S28 | SCA018 ↔ SCA078 @1 | /steps/0/input/message/limit_price | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P068 | S28 | SCA076 ↔ SCA079 @1 | /steps/0/input/message/limit_price | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq |
| P069 | S29, S83, S104, S113 | SCA080 ↔ SCA081 @1 | C ban đầu, dẫn xuất lại cash_available và NAV | /after/C, /after/J, /after/NAV, /after/cash_available, /receipt/committed |
| P070 | S30, S84, S113 | SCA082 ↔ SCA083 @1 | Qs đầu, Q S NAV tính theo | /after/NAV, /after/Q, /after/Qs, /after/S, /receipt/committed |
| P071 | S31 | SCA018 ↔ SCA084 @1 | /q07_decisions/0/voluntary_sell_qty | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P072 | S32 | SCA085 ↔ SCA086 @1 | /q07_decisions/0/buy | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq |
| P073 | S33 | SCA085 ↔ SCA087 @1 | /q07_decisions/0/cap | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq |
| P074 | S34 | SCA085 ↔ SCA088 @1 | /q07_decisions/0/by | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq |
| P075 | S35 | SCA085 ↔ SCA089 @1 | /q07_decisions/0/authorized_reduce_qty | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq |
| P076 | S36 | SCA085 ↔ SCA090 @1 | /steps/0/input/message/qty | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq |
| P077 | S36 | SCA085 ↔ SCA091 @1 | /steps/0/input/message/qty | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq |
| P078 | S37 | SCA085 ↔ SCA092 @1 | /steps/0/input/message/limit_price | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq |
| P079 | S37 | SCA085 ↔ SCA093 @1 | /steps/0/input/message/limit_price | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq |
| P080 | S38 | SCA094 ↔ SCA095 @1 | Qs, dẫn xuất Q S NAV | /after/NAV, /after/Q, /after/Qs, /after/S, /receipt/reason |
| P081 | S39, S40, S117 | SCA040 ↔ SCA042 @3 | /steps/2/input/price | /receipt/reason, /receipt/verdict |
| P082 | S39 | SCA047 ↔ SCA096 @4 | /steps/3/input/price | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P083 | S39 | SCA048 ↔ SCA097 @4 | /steps/3/input/price | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P084 | S40 | SCA042 ↔ SCA098 @3 | /steps/2/input/fill_id | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P085 | S41 | SCA099 ↔ SCA100 @4 | /steps/3/input/fill_id | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P086 | S42 | SCA101 ↔ SCA102 @4 | /steps/3/input/matched_at | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P087 | S43 | SCA103 ↔ SCA104 @3 | /steps/2/input/matched_at | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P088 | S43 | SCA105 ↔ SCA106 @3 | /steps/2/input/matched_at | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P089 | S44 | SCA001 ↔ SCA107 @2 | /steps/1/input/order_id | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P090 | S45 | SCA001 ↔ SCA108 @2 | /steps/1/input/matched_at | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P091 | S46 | SCA109 ↔ SCA110 @2 | /steps/1/input/matched_at | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P092 | S47 | SCA111 ↔ SCA112 @2 | /steps/1/input/side | /after/NAV, /after/Q, /after/Qd, /after/R, /after/S |
| P093 | S47 | SCA001 ↔ SCA113 @2 | /steps/1/input/side | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P094 | S48 | SCA114 ↔ SCA115 @2 | /steps/1/input/matched_at | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P095 | S48 | SCA116 ↔ SCA117 @3 | /steps/2/input/matched_at | /receipt/reason |
| P096 | S49 | SCA118 ↔ SCA119 @2 | /steps/1/input/matched_at | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P097 | S49 | SCA120 ↔ SCA121 @2 | /steps/1/input/matched_at | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P098 | S50 | SCA122 ↔ SCA123 @3 | /steps/1/input/qty | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq |
| P099 | S51, S90 | SCA122 ↔ SCA124 @3 | /steps/2/input/qty | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P100 | S51 | SCA111 ↔ SCA125 @2 | /steps/1/input/qty | /after/NAV, /after/Q, /after/Qd, /after/R, /after/S |
| P101 | S52 | SCA001 ↔ SCA126 @2 | /steps/1/input/price | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P102 | S53 | SCA111 ↔ SCA127 @2 | /steps/1/input/price | /after/NAV, /after/Q, /after/Qd, /after/R, /after/S |
| P103 | S53 | SCA128 ↔ SCA129 @2 | /steps/1/input/price | /after/NAV, /after/Q, /after/Qd, /after/R, /after/S |
| P104 | S54 | SCA130 ↔ SCA131 @5 | /steps/4/input/through | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P105 | S57 | SCA130 ↔ SCA132 @5 | /steps/4/input/fills/0/qty | /receipt/reason, /receipt/verdict |
| P106 | S57 | SCA130 ↔ SCA133 @5 | /steps/4/input/fills/0/price | /receipt/reason, /receipt/verdict |
| P107 | S57 | SCA130 ↔ SCA134 @5 | /steps/4/input/fills/0/order_id | /receipt/reason, /receipt/verdict |
| P108 | S57 | SCA130 ↔ SCA135 @5 | /steps/4/input/fills/0/side | /receipt/reason, /receipt/verdict |
| P109 | S57 | SCA130 ↔ SCA136 @5 | /steps/4/input/fills/0/fill_id | /receipt/reason, /receipt/verdict |
| P110 | S57 | SCA130 ↔ SCA137 @5 | /steps/4/input/fills/0/matched_at | /receipt/reason, /receipt/verdict |
| P111 | S55 | SCA130 ↔ SCA138 @5 | /steps/4/input/fills/0/price | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P112 | S55 | SCA130 ↔ SCA139 @5 | /steps/4/input/fills/0/matched_at | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P113 | S56 | SCA130 ↔ SCA140 @5 | /steps/4/input/fills/0/fill_id | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P114 | S58 | SCA130 ↔ SCA141 @5 | /steps/4/input/fills | /receipt/reason, /receipt/verdict |
| P115 | S59 | SCA130 ↔ SCA142 @5 | /steps/4/input/fills | /receipt/reason, /receipt/verdict |
| P116 | S57 | SCA130 ↔ SCA143 @5 | /steps/4/input/fills/1/qty | /receipt/reason, /receipt/verdict |
| P117 | S57 | SCA130 ↔ SCA144 @5 | /steps/4/input/fills/1/price | /receipt/reason, /receipt/verdict |
| P118 | S57 | SCA130 ↔ SCA145 @5 | /steps/4/input/fills/1/order_id | /receipt/reason, /receipt/verdict |
| P119 | S57 | SCA130 ↔ SCA146 @5 | /steps/4/input/fills/1/side | /receipt/reason, /receipt/verdict |
| P120 | S57 | SCA130 ↔ SCA147 @5 | /steps/4/input/fills/1/fill_id | /receipt/reason, /receipt/verdict |
| P121 | S57 | SCA130 ↔ SCA148 @5 | /steps/4/input/fills/1/matched_at | /receipt/reason, /receipt/verdict |
| P122 | S55 | SCA130 ↔ SCA149 @5 | /steps/4/input/fills/1/price | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P123 | S55 | SCA130 ↔ SCA150 @5 | /steps/4/input/fills/1/matched_at | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P124 | S56 | SCA130 ↔ SCA151 @5 | /steps/4/input/fills/1/fill_id | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P125 | S58 | SCA130 ↔ SCA152 @5 | /steps/4/input/fills | /receipt/reason, /receipt/verdict |
| P126 | S59 | SCA130 ↔ SCA153 @5 | /steps/4/input/fills | /receipt/reason, /receipt/verdict |
| P127 | S57 | SCA130 ↔ SCA154 @5 | /steps/4/input/fills/2/qty | /receipt/reason, /receipt/verdict |
| P128 | S57 | SCA130 ↔ SCA155 @5 | /steps/4/input/fills/2/price | /receipt/reason, /receipt/verdict |
| P129 | S57 | SCA130 ↔ SCA156 @5 | /steps/4/input/fills/2/order_id | /receipt/reason, /receipt/verdict |
| P130 | S57 | SCA130 ↔ SCA157 @5 | /steps/4/input/fills/2/side | /receipt/reason, /receipt/verdict |
| P131 | S57 | SCA130 ↔ SCA158 @5 | /steps/4/input/fills/2/fill_id | /receipt/reason, /receipt/verdict |
| P132 | S57 | SCA130 ↔ SCA159 @5 | /steps/4/input/fills/2/matched_at | /receipt/reason, /receipt/verdict |
| P133 | S55 | SCA130 ↔ SCA160 @5 | /steps/4/input/fills/2/price | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P134 | S55 | SCA130 ↔ SCA161 @5 | /steps/4/input/fills/2/matched_at | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P135 | S56 | SCA130 ↔ SCA162 @5 | /steps/4/input/fills/2/fill_id | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P136 | S58 | SCA130 ↔ SCA163 @5 | /steps/4/input/fills | /receipt/reason, /receipt/verdict |
| P137 | S59 | SCA130 ↔ SCA164 @5 | /steps/4/input/fills | /receipt/reason, /receipt/verdict |
| P138 | S60, S116 | SCA165 ↔ SCA166 @5 | /steps/4/input/fills/0/price | /receipt/reason, /receipt/verdict |
| P139 | S60, S116 | SCA165 ↔ SCA167 @5 | /steps/4/input/fills/1/price | /receipt/reason, /receipt/verdict |
| P140 | S60, S116 | SCA165 ↔ SCA168 @5 | /steps/4/input/fills/2/price | /receipt/reason, /receipt/verdict |
| P141 | S61 | SCA169 ↔ SCA170 @5 | /steps/4/input/through | /receipt/reason, /receipt/verdict |
| P142 | S61 | SCA169 ↔ SCA171 @5 | /steps/4/input/through | /receipt/reason, /receipt/verdict |
| P143 | S62 | SCA172 ↔ SCA173 @6 | /steps/5/input/fills | /receipt/reason, /receipt/verdict |
| P144 | S63 | SCA174 ↔ SCA175 @1 | /steps/0/input/through | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P145 | S63 | SCA174 ↔ SCA176 @1 | /steps/0/input/through | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P146 | S64 | SCA177 ↔ SCA178 @4 | /steps/3/input/fills | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P147 | S65 | SCA179 ↔ SCA180 @4 | /steps/3/input/order_id | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P148 | S66 | SCA181 ↔ SCA182 @2 | /steps/1/at | /receipt/reason |
| P149 | S67, S81, S92, S104 | SCA179 ↔ SCA183 @4 | /steps/2/input/through | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P150 | S68 | SCA184 ↔ SCA185 @1 | /steps/0/input/fill_id | /after/C, /after/P, /after/Qb, /after/Qs, /after/S |
| P151 | S69 | SCA184 ↔ SCA186 @1 | /steps/0/at | /after/C, /after/P, /after/Qb, /after/Qs, /after/S |
| P152 | S69 | SCA184 ↔ SCA187 @1 | /steps/0/at | /after/C, /after/P, /after/Qb, /after/Qs, /after/S |
| P153 | S70 | SCA188 ↔ SCA189 @3 | /steps/2/at | /after/C, /after/P, /after/Qb, /after/Qs, /after/S |
| P154 | S72, S94, S95, S96, S97 | SCA190 ↔ SCA191 @6 | /steps/5/at | /after/C, /after/P, /after/Qb, /after/Qs, /after/S |
| P155 | S75 | SCA190 ↔ SCA192 @6 | /steps/5/input/fill_id | /after/C, /after/P, /after/Qb, /after/Qs, /after/S |
| P156 | S71, S114 | SCA190 ↔ SCA193 @6 | /steps/5/input/fill_id | /after/C, /after/P |
| P157 | S73, S114 | SCA194 ↔ SCA195 @7 | /steps/6/input/fill_id | /after/C, /after/P, /after/Qb, /after/Qs, /after/S |
| P158 | S73 | SCA195 ↔ SCA196 @7 | /steps/6/event_id | /receipt/reason, /receipt/verdict |
| P159 | S74 | SCA197 ↔ SCA198 @7 | /steps/6/input/fills | /receipt/reason, /receipt/verdict |
| P160 | S72, S94, S95, S96, S97 | SCA193 ↔ SCA199 @6 | /steps/5/at | /after/C, /after/P, /after/Qb, /after/Qs, /after/S |
| P161 | S75 | SCA193 ↔ SCA192 @6 | /steps/5/input/fill_id | /after/C, /after/P, /after/Qb, /after/Qs, /after/S |
| P162 | S71, S114 | SCA193 ↔ SCA200 @6 | /steps/5/input/fill_id | /after/C, /after/P |
| P163 | S73, S114 | SCA201 ↔ SCA202 @7 | /steps/6/input/fill_id | /after/C, /after/P, /after/Qb, /after/Qs, /after/S |
| P164 | S73 | SCA202 ↔ SCA203 @7 | /steps/6/event_id | /receipt/reason, /receipt/verdict |
| P165 | S74 | SCA204 ↔ SCA205 @7 | /steps/6/input/fills | /receipt/reason, /receipt/verdict |
| P166 | S72, S94, S95, S96, S97 | SCA200 ↔ SCA206 @6 | /steps/5/at | /after/C, /after/P, /after/Qb, /after/Qs, /after/S |
| P167 | S75 | SCA200 ↔ SCA192 @6 | /steps/5/input/fill_id | /after/C, /after/P, /after/Qb, /after/Qs, /after/S |
| P168 | S71, S114 | SCA200 ↔ SCA190 @6 | /steps/5/input/fill_id | /after/C, /after/P |
| P169 | S73, S114 | SCA207 ↔ SCA208 @7 | /steps/6/input/fill_id | /after/C, /after/P, /after/Qb, /after/Qs, /after/S |
| P170 | S73 | SCA208 ↔ SCA209 @7 | /steps/6/event_id | /receipt/reason, /receipt/verdict |
| P171 | S74 | SCA210 ↔ SCA211 @7 | /steps/6/input/fills | /receipt/reason, /receipt/verdict |
| P172 | S72, S98, S99, S100, S101 | SCA212 ↔ SCA213 @6 | /steps/5/at | /after/C, /after/Qd, /after/Qs, /after/R, /after/cash_available |
| P173 | S75 | SCA212 ↔ SCA214 @6 | /steps/5/input/fill_id | /after/C, /after/Qd, /after/Qs, /after/R, /after/cash_available |
| P174 | S71, S115 | SCA212 ↔ SCA215 @6 | /steps/5/input/fill_id | /after/C, /after/R, /after/cash_available |
| P175 | S73, S115 | SCA216 ↔ SCA217 @7 | /steps/6/input/fill_id | /after/C, /after/Qd, /after/Qs, /after/R, /after/cash_available |
| P176 | S73 | SCA217 ↔ SCA218 @7 | /steps/6/event_id | /receipt/reason, /receipt/verdict |
| P177 | S74 | SCA219 ↔ SCA220 @7 | /steps/6/input/fills | /receipt/reason, /receipt/verdict |
| P178 | S72, S98, S99, S100, S101 | SCA215 ↔ SCA221 @6 | /steps/5/at | /after/C, /after/Qd, /after/Qs, /after/R, /after/cash_available |
| P179 | S75 | SCA215 ↔ SCA214 @6 | /steps/5/input/fill_id | /after/C, /after/Qd, /after/Qs, /after/R, /after/cash_available |
| P180 | S71, S115 | SCA215 ↔ SCA222 @6 | /steps/5/input/fill_id | /after/C, /after/R, /after/cash_available |
| P181 | S73, S115 | SCA223 ↔ SCA224 @7 | /steps/6/input/fill_id | /after/C, /after/Qd, /after/Qs, /after/R, /after/cash_available |
| P182 | S73 | SCA224 ↔ SCA225 @7 | /steps/6/event_id | /receipt/reason, /receipt/verdict |
| P183 | S74 | SCA226 ↔ SCA227 @7 | /steps/6/input/fills | /receipt/reason, /receipt/verdict |
| P184 | S72, S98, S99, S100, S101 | SCA222 ↔ SCA228 @6 | /steps/5/at | /after/C, /after/Qd, /after/Qs, /after/R, /after/cash_available |
| P185 | S75 | SCA222 ↔ SCA214 @6 | /steps/5/input/fill_id | /after/C, /after/Qd, /after/Qs, /after/R, /after/cash_available |
| P186 | S71, S115 | SCA222 ↔ SCA212 @6 | /steps/5/input/fill_id | /after/C, /after/R, /after/cash_available |
| P187 | S73, S115 | SCA229 ↔ SCA230 @7 | /steps/6/input/fill_id | /after/C, /after/Qd, /after/Qs, /after/R, /after/cash_available |
| P188 | S73 | SCA230 ↔ SCA231 @7 | /steps/6/event_id | /receipt/reason, /receipt/verdict |
| P189 | S74 | SCA232 ↔ SCA233 @7 | /steps/6/input/fills | /receipt/reason, /receipt/verdict |
| P190 | S10 | SCA047 ↔ SCA096 @4 | /steps/3/input/price | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P191 | S10 | SCA049 ↔ SCA234 @3 | /steps/2/input/fills | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P192 | S41 | SCA099 ↔ SCA235 @4 | /steps/3/input/matched_at | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P193 | S76, S77, S78, S117 | SCA236 ↔ SCA237 @2 | /steps/0/input/message/limit_price | /receipt/committed, /receipt/order_id, /receipt/reason, /receipt/verdict |
| P194 | S77, S78, S79, S80, S81, S117 | SCA001 ↔ SCA043 @2 | /steps/1/event_id | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P195 | S77 | SCA018 ↔ SCA238 @1 | /steps/0/event_id | /receipt/head |
| P196 | S79 | SCA049 ↔ SCA234 @3 | /steps/2/input/fills | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P197 | S80 | SCA055 ↔ SCA239 @2 | /steps/1/input/message/reason | /receipt/reason, /receipt/source_reason, /receipt/verdict |
| P198 | S81 | SCA018 ↔ SCA240 @1 | /steps/0/input/message/plan_id | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P199 | S82 | SCA241 ↔ SCA242 @3 | /steps/1/input/through | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P200 | S85, S86, S105 | SCA243 ↔ SCA244 @2 | /steps/1/input/price | /after/NAV, /after/P, /after/cash_available |
| P201 | S88, S105 | SCA245 ↔ SCA246 @2 | /steps/1/input/price | /after/NAV, /after/R |
| P202 | S85, S86, S87, S90, S102, S105 | SCA243 ↔ SCA247 @2 | /steps/1/input/qty | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P203 | S88, S89, S91, S102, S103, S105 | SCA245 ↔ SCA248 @2 | /steps/1/input/qty | /after/NAV, /after/Q, /after/Qd, /after/R, /after/S |
| P204 | S52 | SCA243 ↔ SCA249 @2 | /steps/1/input/price | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P205 | S53 | SCA245 ↔ SCA250 @2 | /steps/1/input/price | /after/NAV, /after/Q, /after/Qd, /after/R, /after/S |
| P206 | S83 | SCA251 ↔ SCA252 @1 | /steps/0/input/message/qty | /after/J, /after/cash_available |
| P207 | S84 | SCA085 ↔ SCA090 @1 | /steps/0/input/message/qty | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq |
| P208 | S93 | SCA253 ↔ SCA254 @4 | /steps/2/input/through | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq |
| P209 | S103 | SCA184 ↔ SCA186 @1 | /steps/0/at | /after/C, /after/P, /after/Qb, /after/Qs, /after/S |
| P210 | S105 | SCA001 ↔ SCA255 @2 | p tại mọi ảnh thị trường và NAV đầu tính lại | /after/NAV |
| P211 | S106, S107, S109 | SCA256 ↔ SCA257 @1 | /q07_decisions/0/by | /reads/deliverable_by/by, /reads/deliverable_by/due_by_qty, /reads/deliverable_by/source_shortfall_qty, /reads/deliverable_by/status |
| P212 | S106 | SCA256 ↔ SCA258 @1 | Qs ban đầu, cap Q−N và Q S NAV tính lại | /after/NAV, /after/Q, /after/Qs, /after/S, /reads/deliverable_by/S |
| P213 | S107 | SCA259 ↔ SCA260 @1 | cap, N do Q07 suy ra | /reads/deliverable_by/qty |
| P214 | S108 | SCA261 ↔ SCA262 @1 | /q07_decisions/0/limit_price | /reads/buy_bound/buy_bound, /reads/buy_bound/limit_price |
| P215 | S109 | SCA263 ↔ SCA264 @1 | lượng Q07 và bản sao ở thông điệp | /reads/buy_bound/buy_bound, /reads/buy_bound/qty |
| P216 | S12, S13 | SCA265 ↔ SCA266 @4 | /steps/3/input/message/plan_id | /receipt/reason, /receipt/verdict |
| P217 | S13 | SCA267 ↔ SCA268 @4 | /steps/3/event_id | /receipt/reason |
| P218 | S110 | SCA267 ↔ SCA269 @1 | /steps/0/input/message/state_ref | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P219 | S13, S111 | SCA267 ↔ SCA269 @4 | /steps/0/input/message/state_ref | /receipt/reason, /receipt/seq |
| P220 | S12, S13 | SCA270 ↔ SCA271 @4 | /steps/3/input/message/plan_id | /receipt/reason, /receipt/verdict |
| P221 | S13 | SCA272 ↔ SCA273 @4 | /steps/3/event_id | /receipt/reason |
| P222 | S110 | SCA272 ↔ SCA274 @1 | /steps/0/input/message/state_ref | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P223 | S13, S111 | SCA272 ↔ SCA274 @4 | /steps/0/input/message/state_ref | /receipt/reason, /receipt/seq |
| P224 | S12, S13 | SCA275 ↔ SCA276 @4 | /steps/3/input/message/plan_id | /receipt/reason, /receipt/verdict |
| P225 | S13 | SCA277 ↔ SCA278 @4 | /steps/3/event_id | /receipt/reason |
| P226 | S110 | SCA277 ↔ SCA279 @1 | /steps/0/input/message/state_ref | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P227 | S13, S111 | SCA277 ↔ SCA279 @4 | /steps/0/input/message/state_ref | /receipt/reason, /receipt/seq |
| P228 | S44 | SCA111 ↔ SCA280 @2 | /steps/0/input/message/limit_price | /after/NAV, /after/Q, /after/Qd, /after/R, /after/S |
| P229 | S112 | SCA018 ↔ SCA281 @1 | /steps/0/input/message/plan_id | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P230 | S112 | SCA018 ↔ SCA282 @1 | /steps/0/input/message/unexpected | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P231 | S112 | SCA018 ↔ SCA283 @1 | /steps/0/input/message/action | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P232 | S08 | SCA284 ↔ SCA285 @2 | /steps/1/event_id | /after/C, /after/P, /after/Qb, /after/Qs, /after/S |
| P233 | S13 | SCA055 ↔ SCA286 @2 | /steps/1/input/message/outcome | /receipt/reason, /receipt/verdict |
| P234 | S07 | SCA055 ↔ SCA056 @2 | /steps/1/event_id | /receipt/reason |
| P235 | S37 | SCA085 ↔ SCA287 @1 | /q07_decisions/0/limit_price | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq |
| P236 | S36 | SCA085 ↔ SCA288 @1 | /q07_decisions/0/voluntary_sell_qty | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq |
| P237 | S36 | SCA085 ↔ SCA289 @1 | /q07_decisions/0/voluntary_sell_qty | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq |
| P238 | S37 | SCA085 ↔ SCA290 @1 | /q07_decisions/0/limit_price | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq |
| P239 | S106, S107 | SCA291 ↔ SCA292 @7 | /q07_decisions/1/by | /reads/deliverable_by/by, /reads/deliverable_by/due_by_qty, /reads/deliverable_by/source_shortfall_qty, /reads/deliverable_by/status |
| P240 | S57 | SCA298 ↔ SCA299 @6 | /steps/5/input/fills/1/matched_at | /receipt/reason, /receipt/verdict |
| P241 | S24 | SCA300 ↔ SCA301 @3 | /steps/2/input/message/state_ref | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq |
| P242 | S24 | SCA302 ↔ SCA303 @3 | /steps/2/input/message/state_ref | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P243 | S56 | SCA130 ↔ SCA304 @5 | /steps/4/input/fills | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P244 | S56 | SCA130 ↔ SCA305 @5 | /steps/4/input/fills | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P245 | S56 | SCA130 ↔ SCA306 @5 | /steps/4/input/fills | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P246 | S73 | SCA307 ↔ SCA308 @5 | /steps/4/input/fill_id | /after/C, /after/P, /after/Qb, /after/Qs, /after/S |
| P247 | S72 | SCA309 ↔ SCA310 @4 | /steps/3/at | /after/C, /after/P, /after/Qb, /after/Qs, /after/S |
| P248 | S73 | SCA311 ↔ SCA312 @5 | /steps/4/input/fill_id | /after/C, /after/P, /after/Qb, /after/Qs, /after/S |
| P249 | S72 | SCA313 ↔ SCA314 @4 | /steps/3/at | /after/C, /after/P, /after/Qb, /after/Qs, /after/S |
| P250 | S73 | SCA315 ↔ SCA316 @5 | /steps/4/input/fill_id | /after/C, /after/P, /after/Qb, /after/Qs, /after/S |
| P251 | S72 | SCA317 ↔ SCA318 @4 | /steps/3/at | /after/C, /after/P, /after/Qb, /after/Qs, /after/S |
| P252 | S73 | SCA319 ↔ SCA320 @5 | /steps/4/input/fill_id | /after/C, /after/Qd, /after/Qs, /after/R, /after/cash_available |
| P253 | S72 | SCA321 ↔ SCA322 @4 | /steps/3/at | /after/C, /after/P, /after/Qb, /after/Qs, /after/S |
| P254 | S73 | SCA323 ↔ SCA324 @5 | /steps/4/input/fill_id | /after/C, /after/Qd, /after/Qs, /after/R, /after/cash_available |
| P255 | S72 | SCA325 ↔ SCA326 @4 | /steps/3/at | /after/C, /after/Qd, /after/Qs, /after/R, /after/cash_available |
| P256 | S73 | SCA327 ↔ SCA328 @5 | /steps/4/input/fill_id | /after/C, /after/P, /after/Qb, /after/Qs, /after/S |
| P257 | S72 | SCA329 ↔ SCA330 @4 | /steps/3/at | /after/C, /after/Qd, /after/Qs, /after/R, /after/cash_available |
| P258 | S48 | SCA331 ↔ SCA332 @5 | /steps/4/input/matched_at | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P259 | S112 | SCA018 ↔ SCA333 @1 | /steps/0/input/message/action | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P260 | S112 | SCA018 ↔ SCA334 @1 | /steps/0/input/message/actual_executable_quantity | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P261 | S112 | SCA018 ↔ SCA335 @1 | /steps/0/input/message/branch_id | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P262 | S112 | SCA018 ↔ SCA336 @1 | /steps/0/input/message/cutoff | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P263 | S112 | SCA018 ↔ SCA337 @1 | /steps/0/input/message/decision_id | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P264 | S112 | SCA018 ↔ SCA338 @1 | /steps/0/input/message/excess_qty | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P265 | S112 | SCA018 ↔ SCA339 @1 | /steps/0/input/message/execution_available | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P266 | S112 | SCA018 ↔ SCA340 @1 | /steps/0/input/message/expires_at | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P267 | S112 | SCA018 ↔ SCA341 @1 | /steps/0/input/message/history_id | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P268 | S112 | SCA018 ↔ SCA342 @1 | /steps/0/input/message/intent_id | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P269 | S112 | SCA018 ↔ SCA343 @1 | /steps/0/input/message/limit_price | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P270 | S112 | SCA018 ↔ SCA344 @1 | /steps/0/input/message/min_excess_qty | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P271 | S112 | SCA018 ↔ SCA345 @1 | /steps/0/input/message/outcome | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P272 | S112 | SCA018 ↔ SCA346 @1 | /steps/0/input/message/price_ref | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P273 | S112 | SCA018 ↔ SCA347 @1 | /steps/0/input/message/qty | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P274 | S112 | SCA018 ↔ SCA348 @1 | /steps/0/input/message/reduce_by | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P275 | S112 | SCA018 ↔ SCA349 @1 | /steps/0/input/message/required_qty | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P276 | S112 | SCA018 ↔ SCA350 @1 | /steps/0/input/message/rule_id | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P277 | S112 | SCA018 ↔ SCA351 @1 | /steps/0/input/message/state_ref | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P278 | S112 | SCA018 ↔ SCA352 @1 | /steps/0/input/message/warning | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P279 | S10 | SCA050 ↔ SCA353 @3 | /steps/2/event_id | /receipt/head |
| P280 | S30 | SCA354 ↔ SCA355 @3 | Qs đầu, Q S NAV tính theo | /after/NAV, /after/Q, /after/Qs, /after/S, /receipt/committed |
| P281 | S22 | SCA070 ↔ SCA356 @1 | /steps/0/input/message/expires_at | /receipt/reason |
| P282 | S23 | SCA357 ↔ SCA358 @1 | /steps/0/at | /receipt/reason |
| P283 | S24 | SCA073 ↔ SCA359 @3 | /steps/2/input/message/state_ref | /receipt/reason |
| P284 | S25 | SCA360 ↔ SCA361 @3 | /steps/1/input/qty | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P285 | S28 | SCA081 ↔ SCA362 @1 | /steps/0/input/message/limit_price | /receipt/reason |
| P286 | S55 | SCA130 ↔ SCA363 @5 | /steps/4/input/fills/0/qty | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P287 | S55 | SCA130 ↔ SCA364 @5 | /steps/4/input/fills/1/qty | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P288 | S55 | SCA130 ↔ SCA365 @5 | /steps/4/input/fills/2/qty | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P289 | S03 | SCA366 ↔ SCA367 @2 | /steps/1/input/qty | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P290 | S03 | SCA366 ↔ SCA368 @3 | /steps/2/input/qty | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P291 | S03 | SCA366 ↔ SCA369 @4 | /steps/3/input/qty | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P292 | S01 | SCA001 ↔ SCA014 @2 | /steps/1/input/price | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P293 | S01 | SCA001 ↔ SCA370 @2 | /steps/1/input/price | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb |
| P294 | S02 | SCA018 ↔ SCA371 @1 | /steps/0/input/message/required_qty | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id |
| P295 | S29, S104 | SCA372 ↔ SCA373 @3 | C và hai số dẫn xuất | /after/C, /after/J, /after/NAV, /after/cash_available, /receipt/committed |
| P296 | S01 | SCA039 ↔ SCA374 @3 | /steps/2/input/price | /receipt/reason, /receipt/verdict |
| P297 | S08 | SCA375 ↔ SCA376 @2 | /steps/1/event_id | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P298 | S11 | SCA377 ↔ SCA378 @4 | /steps/2/input/fills | /receipt/reason, /receipt/verdict |
| P299 | S17 | SCA085 ↔ SCA379 @1 | /steps/0/input/message/intent_id | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq |
| P300 | S18 | SCA085 ↔ SCA380 @1 | /steps/0/input/message/plan_id | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq |
| P301 | S115 | SCA381 ↔ SCA382 @7 | /steps/6/input/fill_id | /after/C, /after/Qd, /after/Qs, /after/R, /after/cash_available |
| P302 | S115 | SCA381 ↔ SCA383 @8 | /steps/7/input/fill_id | /after/C, /after/Qd, /after/Qs, /after/R, /after/cash_available |
| P303 | S115 | SCA381 ↔ SCA384 @9 | /steps/8/input/fill_id | /after/C, /after/Qd, /after/Qs, /after/R, /after/cash_available |
| P304 | S118 | K1 ↔ K2 @2 | /steps/1/at | /after/NAV |
| P305 | S119 | SCA251 ↔ N01 @1 | quyền Q07, cùng lượng | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P306 | S120 | SCA076 ↔ N02 @1 | quyền Q07 và các trường đi kèm | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P307 | S121 | SCA076 ↔ N03 @1 | quyền Q07 và các trường đi kèm | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P308 | S122 | SCA251 ↔ N05 @1 | cap và hai trường phụ thuộc | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P309 | S122 | N06 ↔ N04 @2 | /q07_decisions/0/buy | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P310 | S123 | SCA018 ↔ N07 @1 | /steps/0/input/message/execution_available | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P311 | S124 | SCA018 ↔ N08 @1 | /steps/0/input/message/actual_executable_quantity | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P312 | S125 | SCA018 ↔ N09 @1 | /steps/0/input/message/outcome | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P313 | S126 | SCA076 ↔ N10 @1 | /steps/0/input/message/warning | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P314 | S127 | SCA302 ↔ N11 @3 | /steps/2/input/message/qty | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P315 | S128 | SCA302 ↔ N12 @3 | /steps/2/input/message/limit_price | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P316 | S129 | SCA076 ↔ N13 @1 | /steps/0/input/message/cutoff | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P317 | S130 | SCA076 ↔ N14 @1 | /steps/0/input/message/expires_at | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P318 | S131 | SCA076 ↔ N15 @1 | /steps/0/input/message/reduce_by | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P319 | S132 | SCA018 ↔ N16 @1 | /steps/0/input/message/excess_qty | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P320 | S133 | SCA018 ↔ N17 @1 | /steps/0/input/message/excess_qty | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P321 | S134 | SCA018 ↔ N18 @1 | /steps/0/input/message/min_excess_qty | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P322 | S135 | SCA018 ↔ N19 @1 | /steps/0/input/message/min_excess_qty | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P323 | S136 | SCA001 ↔ N20 @2 | /steps/1/input/unexpected | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P324 | S137 | SCA001 ↔ N21 @2 | /steps/1/input/price | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P325 | S138 | SCA001 ↔ N22 @2 | /steps/1/input/side | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P326 | S139 | SCA001 ↔ N23 @2 | /steps/1/input/fill_id | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P327 | S140 | SCA001 ↔ N24 @2 | /steps/1/input/order_id | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P328 | S141 | SCA037 ↔ N25 @1 | /steps/0/input/unexpected | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P329 | S142 | SCA179 ↔ N26 @4 | /steps/3/input/unexpected | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P330 | S143 | SCA184 ↔ N27 @1 | /steps/0/input/unexpected | /after/C, /after/P, /after/Qb, /after/Qs, /after/S, /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P331 | S144 | SCA179 ↔ N28 @4 | /steps/3/input/order_id | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P332 | S145 | SCA184 ↔ N29 @1 | /steps/0/input/fill_id | /after/C, /after/P, /after/Qb, /after/Qs, /after/S, /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P333 | S146 | N30 ↔ N31 @4 | qty X và bản sao bắt buộc trong fills | /after/NAV, /after/P, /after/Q, /after/Qb, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P334 | S147 | N33 ↔ N32 @5 | /steps/4/event_id | /receipt/reason, /receipt/verdict |
| P335 | S148 | N35 ↔ N34 @1 | /steps/0/input/order_id | /receipt/reason |
| P336 | S149 | N36 ↔ N37 @1 | /steps/0/input/fills | /receipt/reason, /receipt/verdict |
| P337 | S122 | SCA076 ↔ N38 @1 | /q07_decisions/0/buy | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P338 | S150 | SCA018 ↔ L161-01 @1 | /steps/0/input/message/plan_id | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P339 | S151 | SCA018 ↔ L161-02 @1 | /steps/0/input/message/intent_id | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P340 | S152 | SCA018 ↔ L161-03 @1 | /steps/0/input/message/rule_id | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P341 | S153 | SCA018 ↔ L161-04 @1 | /steps/0/input/message/reason | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/source_reason, /receipt/verdict |
| P342 | S154 | SCA018 ↔ L161-05 @1 | /steps/0/input/message/qty | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P343 | S155 | SCA018 ↔ L161-06 @1 | /steps/0/input/message/actual_executable_quantity | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P344 | S156 | SCA018 ↔ L161-07 @1 | /steps/0/input | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/source_reason, /receipt/verdict |
| P345 | S157 | SCA018 ↔ L161-08 @1 | /steps/0/input/message | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/source_reason, /receipt/verdict |
| P346 | S158 | SCA037 ↔ L161-09 @1 | /steps/0/input/fills | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P347 | S159 | SCA179 ↔ L161-10 @3 | /steps/2/input/fills/0 | /receipt/committed, /receipt/head, /receipt/reason, /receipt/seq, /receipt/verdict |
| P348 | S160 | L165-01 ↔ L165-02 @5 | /steps/4/input/fills | /receipt/reason, /receipt/verdict |
| P349 | S161 | SCA018 ↔ L165-03 @1 | /steps/0/input/message/required_qty | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P350 | S162 | SCA018 ↔ L165-04 @1 | /steps/0/input/message/warning | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P351 | S163 | L165-04 ↔ L165-05 @1 | /steps/0/input/message/required_qty | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P352 | S164 | N09 ↔ L165-06 @1 | /steps/0/input/message/outcome | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P353 | S165 | N19 ↔ L165-07 @1 | /steps/0/input/message/min_excess_qty | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P354 | S166 | N18 ↔ L165-08 @1 | /steps/0/input/message/min_excess_qty | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P355 | S167 | SCA018 ↔ L165-09 @1 | /steps/0/input/message/cutoff | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P356 | S168 | SCA018 ↔ L165-10 @1 | /steps/0/input/message/expires_at | /after/J, /after/cash_available, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P357 | S169 | SCA001 ↔ L165-11 @2 | /steps/1/input/matched_at | /after/J, /after/NAV, /after/P, /after/Q, /after/Qb, /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |
| P358 | S170 | SCA077 ↔ L165-12 @1 | /steps/0/input/message/qty | /receipt/committed, /receipt/head, /receipt/order_id, /receipt/reason, /receipt/seq, /receipt/verdict |

P308, P309 và P337 áp dụng S122 theo C10. P347 so tiền tố ba bước của SCA179. P348 chỉ đổi thứ tự mảng fills, không đổi giá trị của khớp nào. P358 có thêm đối chứng bằng trần tại SCA076, nhánh V đòi đúng lượng ở SCA085 và SCA090. Toàn bộ đường dẫn và chênh lệch nằm trong ma_tran.json.
