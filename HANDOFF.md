# 《銀河飛將 III》正體中文化交接

## 2027-01-01 12:44–12:51 T5 首次實機通過基拉星入星、結局與退出

PID 55792，preload=0，exit=0x00000000。日誌與設定已備份至 `build/kilrah-t5-20270101-124414-55792/`。三份 INI 與 12:18 的 T4 備份相同。Windows 應用程式事件未見對應錯誤，未發現新傾印檔。

- 入星影片 sc_a176a.mp4 播放結束時 returned=99，562 ms 後首幀飛行畫面提交完成。期間舊音樂播放器清理完成，舊執行緒發出 release，新執行緒啟動並就緒。全程五次 music.dispose end 都出現在對應的 music.worker release 之前。
- 結局影片 sc_178a.mp4 在 82.4 秒處停止。程式通過 T4 最後記錄的 WSG_NDX.WSG 查詢，接著記錄 window.close，音樂、影片與顯示資源清理完成。此輪沒有 exit.menu request。
- T5 目前有一次完整任務與兩次短程 Esc 測試正常退出。入星閃退過去為間歇性，仍未確認根因或排除復發。

## 2027-01-01 12:42 T5 實機 Esc 退出兩次成功

兩份原始日誌已備份至 `build/t5-exit-20270101-1242/`。安裝的 DLL 與 T5 建置相符，兩次皆 preload=0、exit=0x00000000，當分鐘 Windows 應用程式事件未見對應錯誤。

- PID 50872 在首段影片前要求退出，音樂播放器清理完成後才發出 worker release，顯示資源清理完成。
- PID 58392 播放 sc_175a 後切換音樂執行緒，已提交飛行畫面。Esc 退出後飛行資源、音樂、影片和顯示資源清理皆有完成紀錄。兩次都是 exit.menu request 路徑，與先前的 window.close 測試分開計算。
- 本輪未進入 sc_a176a 或 sc_178，不能據此判定入星閃退或結局後退出異常已解決。

## 2027-01-01 Windows Alcor T5 音樂執行緒與退出測試

交付檔為 `build/partner-1.0.1-Alcor-T5/WC3-ZH-1.0.1-Windows-Alcor-T5.zip`。請用新資料夾及新副本，不覆蓋 T4。每次由 T5 啟動器啟動並退出後，在 `T5-Logs` 查閱對應 PID 的退出碼與各階段。先測一般退出選單，之後自然遊玩時觀察入星和結局後退出，三種情境需分開判讀。

- 原增強版的音樂執行緒在銷毀 VLC 播放器前就清掉執行旗標，停止回呼仍可存取遊戲音樂資料。T5 讓執行緒獨自持有播放器，暫停、資料載入和更新共用鎖，停止時先撤下共用指標，在鎖外銷毀播放器，再通知遊戲完成。記錄退出選單要求、視窗關閉、音樂清理及顯示資源釋放。這是針對清理順序的實驗性修正，尚無證據認定它是入星或退出異常的根因。
- `tools/check_music_worker.cpp` 的替身測試各跑 2000 輪。T4 每輪均在銷毀前清除旗標，T5 為零。模擬等候期間收到停止要求的 1000 輪，T4 仍多更新一次，T5 為零。這些是程式執行順序的觀察，並非當機率。另以靜音輸入和實際 VLC 進行 20 次停止測試。14 組隔離播放、兩輪模擬片尾、日誌保存、啟動器開關、輕量安裝及 ZIP 校驗通過。
- 在 `build/alcor-t5/verify-t5/Kilrathi_Saga` 實際啟動遊戲，開場影片播放中要求關閉視窗。music.dispose 結束後才有 music.worker release、music.thread.destroy end、music.class.release，隨後 display.exit end，退出碼為 0。這輪直接啟動遊戲，紀錄在該副本的 wc3w_en.log。尚未在完整任務或結局後按 Esc 重現。
- 從乾淨 T4 產生目錄執行 `python tools/prepare_t5.py build/alcor-t4/src build/alcor-t5/src`，輸出需使用新目錄。59 個 C++ 原始檔與標頭已驗證可重製。依 `build/alcor-t5/compile.cmd` 編譯 x86 DLL，沿用 tools/build_ship.cmd 的 CL 設定。使用 T5 的私有 stage 與輸出執行 `build/alcor-t5/pack.py`，啟動器及打包使用 `--alcor-t5`。正式版不自動採用這個實驗。

## 2027-01-01 12:18–12:26 T4 進入基拉星成功，結局之後異常退出

PID 37404，預載關閉。自動日誌、設定、事件及傾印已備份在本機 `build/kilrah-t4-20270101-121847-37404/`。此輪作為成功切換地表的參考，不能當作正常退出樣本。

- sc_a176a 播至 end，returned=99。player.stop、hd.sequence、script.advance、movie.messages.remove 全部完成，未走 HD 淡出。接著查找任務音樂、載入 EXCPITT、初始化視角和儀表。從影片 end 至 flight.present end 為 656 ms，約 254 秒後才進入第二次飛行資源釋放。未重現 T2、T3 的入星故障。
- 使用者確認最後主動按 Esc 離開。sc_178a 播放約 111 秒後記錄 stop，淡出完成。最後一筆為 WSG_NDX.WSG 查找返回。12:26:42 Windows 記錄 0xC0000005 讀取違規，12:26:48 啟動器保存相同退出碼。PID 37404 的 WC3W.EXE+0x80D2F 及可辨識的返回位置 +0x84A39 與 12/29 A-GOG 的 PID 33168 一致，與 T2/T3 的 +0x80B47 不同。歸類為主動退出時發生例外。日誌未記錄按鍵時間，無法判定 Esc 或存檔查找是原因。

## 2027-01-01 Windows Alcor T4 過場結束診斷

完整 ZIP 與校驗檔在 `build/partner-1.0.1-Alcor-T4/`，測試與本機建置在 `build/alcor-t4/`。請只交付 ZIP。Windows 啟動器建置及打包都要加 `--alcor-t4` 並搭配含 TransitionTrace 的 DLL。T4 預設不預載，保留原本的播放器生命週期。正常和異常退出後由啟動器在自身的 `T4-Logs/` 分開保存 PID、退出碼、預載狀態及本次日誌。若啟動器也被終止，可能沒有產生檔案。

- 以 `sc_a176a.mp4` 的 T4 end 為起點，檢查 player.stop、hd.sequence、script.advance、movie.messages.remove、fade、hd.movie。另有 regular.sequence 及 native.play 路徑。依實際分支判讀，淡出可能省略。停止播放器後可能繼續使用最後畫面，player.delete 通常在下次播放前或退出時出現。
- 接著看 resource.lookup（每次 HD 過場最多十二次）、cockpit.load、cockpit.view、flight.text、flight.instruments 及 flight.present。第一個成功的飛行畫面 Present 呼叫返回時記錄 end。這些是可見的場景切換節點，不代表地表所有資料都已載入。未成對的紀錄須配合當次事件與執行緒判讀。
- T3 的 sc_175a 停止至 sc_a176a 開始間隔，成功為 206.766 秒，失敗為 54.812 秒。間隔也可能包含選單或暫停，尚無因果證據。
- 已完成 14 組隔離播放測試、兩輪基拉星影片片尾流程測試（原生劇情與顯示器介面以替身模擬）、安裝、預載開關、模擬正常及異常退出的紀錄保存。未以完整任務重現，尚未確認根因或修復。使用者的原安裝未變更。

## 2027-01-01 12:06 基拉星 T3 關閉預載仍閃退

使用者描述這次畫面與聲音同時停止。日誌、診斷報告、事件、設定、存檔及 PID 54264 傾印已存至本機 `build/kilrah-t3-crash-20270101-120623/`，僅供本機分析。安裝 DLL 與 T3 相符，兩輪 T3 的遊戲設定、movies.ini 和版本檔一致。

- 12:00 成功與 12:06 失敗均為 preload=0。兩輪 sc_a176a.mp4 從 T3 play 至 T3 end 分別為 6562 與 6563 ms，均 returned=99，無 stall 或缺段。最後的 media_ms 為 VLC 非同步時間樣本，不能據此判定提前結束。
- 12:06:24 事件及傾印顯示 WC3W.EXE+0x80B47 讀取違規 0xC0000005。兩個可辨識的框架返回位置 +0x80DD0、+0x85937 也與上午 T2 的 PID 53812 一致。相同失敗位置不能確認損壞來源。
- 更正先前對播放中停格的推測。此次已進入 EndReached 回呼，T3 的 end 記錄早於狀態更新、Stop、腳本推進及淡出，不能證明上述操作完成。下次在這些步驟前後及地表畫面初始化處加成對記錄。暫不要求玩家重複切換預載。

## 2027-01-01 基拉星 T3 關閉預載，首次成功

12:00:06 的完整日誌、診斷報告與設定保存在本機 `build/kilrah-t3-20270101-120006/`。DLL 與 T3 相符，五次 setup 全部為 preload=0。兩次的 wc3w_en.ini、遊戲內設定內容與 Upscaled movies.ini 一致。

第一次 Flight release 有 begin/end。218 ms 後開始設定 sc_a176a.mp4，播放至 end，最後回報 media_ms=6353、returned=99。四次樣本的提交與返回數相等，無 stall、缺段或解碼錯誤。約 430 秒後才有第二次 Flight release，接著 sc_178a、b、e 播完。sc_a176a.mp4 雜湊符合原版 Upscaled 清單，該場景清單只有 A。此次看不到緊接的預載對象，不能歸因於關閉預載。T2 未記下片名，尚無同場景失敗樣本可對照。後續優先保留 T3 同設定重現的完整日誌與同次當機事件。

## 2027-01-01 Windows Alcor T3 播放中停格診斷

測試包在 `build/partner-1.0.1-Alcor-T3/`，隔離建置與測試在 `build/alcor-t3/`。保留 T2 缺段處理。使用 T3 啟動器（編譯旗標 ALCOR_T3），由子程序環境 WC3_ZH_T3 傳遞預載模式。未設定時沿用一般播放流程，無監測執行緒。未修改玩家安裝。

1. 另建副本，使用相同存檔與設定。第一輪預設不預載，第二輪在「疑難排解」勾選「下次啟動時預載下一段影片」。每次結束後、重新啟動遊戲前匯出報告。檢查 T3 setup 中的 preload=0 或 1，確認是否實際存在後續分段。
2. 監測每 250 ms 檢查一次，約每兩秒記錄樣本。1.5 秒未見畫面提交函式返回會記錄 stall，恢復時記錄 resumed。lock、present、returned 分別是影格鎖定嘗試、呼叫及返回計數。media_ms 與 last_ms 取自 VLC 時間事件，非精確影格時間。返回不保證螢幕已刷新，停頓短於門檻也可能沒有 stall。
3. 十二組隔離測試通過，包括預載開關、三段連播、模擬提交延遲、T2 缺段與回退。已驗證 7-Zip、讀取權限、輕量副本及診斷開關。尚未在基拉星實機重現，請勿宣稱已修復。

## 2027-01-01 T2 最終任務進入基拉星時閃退

使用者回報發生於轟炸基拉星任務進入星球時。11:15:24 Windows 應用程式事件 1000 與 PID 53812 的傾印相符。已備份到本機 `build/kilrah-20270101-111517/`，包含私人存檔與傾印，請勿隨測試包散布。安裝的 DLL、Patch 及 T2 建置雜湊相同，Upscaled 的 movies.ini 與原始清單一致。

- 遊戲日誌最後為 Flight release #1 begin（可用虛擬位址空間 1349 MiB）及 end（0 ms）。未見略過缺段或原生定位失敗。GENERAL、FLIGHT、MOVIE 均為 0，因此無法由日誌判斷影片有無播放或場景載入進度。
- WC3W.EXE 1.0.0.2 發生 0xC0000005 讀取違規，偏移 0x80B47。依上游 wc3w.cpp 的主記憶體配置與釋放函式位置，優先查場景切換期間的記憶體配置。12/29 兩次中文副本為 0x80E7A，A-GOG 為 0x80D2F。這些位置相近但不同，無法由此判定同因，也無法推斷是哪個元件先出錯。
- 使用者確認進入基拉星的過場已開始，播放途中閃退。影片名稱、分段與播放秒數尚未確認。T2 建立播放清單時已檢查缺段，播放當段時可能預載下一段，若有後續分段則可能在片尾前一秒開始銜接。不能從最後一行 Flight release 推定當機發生在釋放時或片尾。
- 使用者補充症狀順序為畫面先停住、聲音繼續播放、隨後閃退。T2 只在 on_end_reached 檢查最後一次 Display_Dx_Present 返回後的時間，超過 1500 ms 或無影格才記錄 Movie video gap。播放中途當機可能完全沒有此行，聲音持續也可能來自已緩衝的音訊。
- 後續以相同進度在獨立副本開啟 GENERAL、FLIGHT、MOVIE，核對播放路徑、SetMedia、on_play、預載與 end reached 的順序。應於播放期間記錄影格送達、畫面提交前後與播放時間，避免僅在片尾偵測停頓。原安裝未變更。

## 2026-12-31 Windows Alcor T2 測試包

位置為 `build/partner-1.0.1-Alcor-T2/`，本機建置與隔離測試在 `build/alcor-t2/`。使用全新資料夾與原版 movies.ini，不套用 T1 SkipE。測試後請記下存檔編號、是否跳過影片、恢復操作前最後畫面及 T2 診斷報告。

播放器依原始場景名稱判斷，涵蓋 sc_a、sc_b、sc_c 後接一至三位數字，以及 lift、sc_204、sc_205。這是依命名推定的範圍，未逐一驗證所有劇情。套用 movies.ini 對應後僅在檔案不存在時自動略過。日誌搜尋 `Movie skip missing` 或 `Movie skip whole sequence`。其餘場景保留原有回退機制。

已驗證三段實際 A→E 案例、合成的缺開頭、缺中段、全缺、三段齊全、損壞檔、普通編號及 jump，共十組隔離測試。7-Zip 解壓、SHA-256、輕量安裝和啟動器驗證通過。尚未驗證遊戲內完整場景切換或確認閃退根因。測試檔案含本機影片，對外只提供 T2 ZIP。

## 2026-12-31 玩家回報 Windows 1.0.1 Alcor T1 影片後仍閃退

本機資料在 `Err_log/WC3_save file_error log 261231/`。報告及存檔請勿打包。啟動器報告有 6 筆手動存檔，最新為 07（CD4），02（CD3）與上次收到的 02 逐位元相同。報告沒有記錄實際載入哪一筆。請先核對存檔及重現步驟。

- 診斷報告的 Flight release #1 有 begin 和 end，耗時 16 ms。最後的影片錯誤為 sc_a160 分支 4（E），不同於上次的 sc_a139。兩種畫質的原始清單均只列出 sc_a160a.mp4。
- 在 B-ZH 目錄執行隔離播放器 `build/alcor-build/gap.exe`，參數 `a sc_a160` 正常播完，`ae sc_a160` 播完 A 後回報 E 的 played=0、error=1。兩次均只有 A 送入 VLC，退出碼皆為 0。結果在同目錄的 `sc_a160 a.log` 和 `sc_a160 ae.log`。此測試未執行遊戲的原生播放器定位或場景切換。
- `Mod_Movies.cpp` 的 Play_Movie_Sequence 在原生定位失敗時保留成功旗標，繼續停止播放器並準備淡出。過去 A-GOG-3770-24848 在 sc_a139 也有相同兩行錯誤，之後進入駕駛艙並正常退出。末行不足以定位閃退。
- 後續應比對同一存檔下完整播放與跳過的結果，記錄影片停止、淡出、物件銷毀、後續場景及遊戲退出碼，對照同次 Windows 應用程式錯誤事件。此次回傳沒有原始日誌或當機傾印。

## 2026-12-30 Alcor 任務閃退調查

**根因未確認。** 隔離版已編譯至 `build/alcor-build/src/wc3en.dll`。本輪未替換 A-GOG、B-ZH、C-Trace 或正式包的 DLL。下方 12/22 的發行資訊保留作歷史紀錄。

- 影片分支缺檔時略過預載與片尾接播，保留錯誤狀態供原流程處理。先前隔離日誌 `build/alcor-build/sc_a139 ae.log` 和 `sc_a140 ae.log` 只有 A 段進入 SetMedia。後者約 72.5 秒到達片尾，E 段回報 error=1、active=0。尚未在本輪新 DLL 重跑完整劇情。
- 修正遊戲日誌未轉傳格式參數的問題。兩執行緒共 800 行、銷毀數量、百分號和長訊息截斷測試通過。舊日誌的物件數量不宜作為記憶體損壞的證據。
- `src/diagnostics/FlightRelease.h` 記錄飛行工作區釋放前後的序號、可用虛擬位址空間及耗時。替身測試確認原操作只呼叫一次。實機若只有 begin 沒有對應 end，應比對同一次當機傾印，單靠缺行無法認定釋放失敗。
- 跳躍字幕在記錄與翻譯前依長度欄位限制讀取，涵蓋無結尾零、空字串及內嵌零。飛行通訊影片與 VLC 回呼共用的狀態旗標改用原子操作。這些修改仍無法排除回呼與物件銷毀重疊。
- x86 AddressSanitizer 隔離測試通過。飛行介面涵蓋 1,277 個顯示項目與 9 種高度，簡報涵蓋 177 個項目與 7 種高度。測試未涵蓋遊戲本體的配置器和完整 VLC 生命週期。

下次以獨立副本載入相同 TEST 存檔，記下任務路線、影片是否跳過及結束時間，對照原版與新 DLL 的日誌、退出碼及當機傾印。`B-ZH.cmd` 收集日誌成功就會回傳 0，遊戲實際退出碼須讀取 `Logs/<該次目錄>/exit.txt`。既有 A-GOG-3029-9792 記錄一次 0xC0000005，尚未證實與回報的閃退發生在同一步驟。

## 歷史發行紀錄

2026-12-22 · 1.0.0 正式包 · Windows 與 Apple 晶片 Mac（CrossOver）

**交付檔**　本機 `build/release/1.0.0/` 內有 `WC3-ZH-1.0.0-Windows.zip`、`WC3-ZH-1.0.0-Mac-AppleSilicon-CrossOver.zip` 及 `SHA256SUMS.txt`。兩包均已驗證 ZIP、SHA-256、使用說明與操作速查卡，377 個中文化檔案逐一相同。發行檔不納入 Git，另於 GitHub Release 發布。

**版本辨識**　Windows 正式包與[輕量安裝](reports/phase-15.md) Preview2 的 SHA-256 相同。先前未含輕量安裝的同版號 Windows 包已移至 `build/release/archive/1.0.0-before-light/`。Mac 採完整獨立安裝，請看 [Mac 使用須知](reports/mac-readme.txt)。

**Windows 主線已通關（瑞秋線）。** 玩家確認在 Alt+O 選擇搖桿並儲存後，Xbox 左類比可正常操控。通關後加入的輸入法、全螢幕及操控選項另外驗證。其他劇情分支、不同結局與 Apple 晶片 Mac 仍分開追蹤。夥伴使用的 Beta 1 未變。

## 接手後怎麼開始

[P14 影片版本](reports/phase-14.md) 在「遊戲設定」切換母帶升頻版與原始母帶版。預設仍用 Upscaled，首次選 Source 時從原版複製並校驗，另需約 6 GB。Windows 遊戲與影片鑑賞室共用選擇。Mac 於 1.0.0 建置時已執行 Actions。

[P13 平台存檔](reports/phase-13.md) 在 Windows「存檔管理 → 平台存檔同步」加入手動雙向複製，並可按副本及平台選擇離開遊戲後自動匯出。預設關閉。兩種隔離目錄已驗證 39 筆進度與索引往返、備份及衝突保護。尚未驗證平台實際上傳或跨機還原。Steam 同時監看本機 GOG 使用的 Roaming 位置，實測前請保留獨立備份。

[P12 啟動器紀錄](reports/phase-12.md) 涵蓋多副本、手動存檔備份與還原、遊戲設定、艦內轉場、操作說明、影片鑑賞、診斷與本機套件更新。**獨立字幕設定、遊戲檔案檢查與修復已擱置。** 原有通訊底色設定保留。

本機直接執行 `build\p3\WC3-ZH.exe`。選取手動存檔並按「繼續遊戲」或「讀取選定紀錄」，進入「值勤紀錄」後按「返回」。複製過的存檔可能改變排序，請核對名稱。也可執行 `tools\continue_ship.cmd` 接續最近進度。單獨執行 `tools\preview_ship.cmd` 會從開場開始。

- **保留進度**　`build\p3\Kilrathi_Saga` 是日常試飛副本。重建前關閉遊戲與啟動器。若需重做副本，先另存整份存檔、索引與 INI。請勿清空 `build` 或直接改動 GOG、Steam 原版。
- **選擇來源**　首次建立副本時會搜尋兩個平台，同時找到就預選 GOG，可改選 Steam 或手動指定。已有副本時直接使用現有進度。切換來源不會覆寫副本。
- **讀檔排錯**　啟動器從存檔 `INFO` 取得光碟編號，搭配從零起算的欄位，例如 `-c2 -w0`。只傳 `-w` 曾造成視窗一閃即逝。若只看到中文、看不到值勤紀錄底圖，檢查 [ShipText.cpp](src/text/ShipText.cpp) 的啟動讀檔色盤初始化。

## 下一輪實飛驗收

12 月 22 日已更新日常副本，舊版在 `build/p12/before-input-20261222-124255`。核對 377 個中文化檔案，40 個 WSG、3 個 INI、1 個 DAT 和 1 個手把配置未變。請在中文輸入法啟用時測試起飛、通訊、Alt+Tab 切回與呼號輸入。從「飛行設定」切換操控裝置，再與 Alt+O 交叉驗證。詳見 [P12](reports/phase-12.md)。

**優先試滑鼠相對移動**　日常副本已更新，舊版在 `build/p12/before-relative-mouse-20261221-163255`。預設沿用傳統搖桿。開啟「飛行設定」→「滑鼠控制模式」→「相對移動（FPS）」，先試 75% 或 100%。瞄準遠方目標，檢查微移、停手、反向、右鍵滾轉與油門、Alt+O、導航圖和切回視窗。模擬測試與讀檔通過，尚待實際飛行。詳見 [P12](reports/phase-12.md)。

| 優先 | 操作與判定 | 目前證據 |
|---|---|---|
| 1 | 箭矢式「設定 1400」時看航速旁的琥珀色提示。用提示鍵解除後，試鍵盤減速和滾輪。正常飛行時提示應消失，不能遮住設定值。 | 原版控制程式可重現持續後燃和側滑對油門的影響。獨立副本已模擬五種操作，九種高度通過排版測試。當次失控的確切原因仍待確認。 |
| 2 | 向勝利號申請降落，羅林斯說話時按 A。進入降落場景後，通訊影像、字幕和語音應停止，其他音效應保留。若降落遭拒，通話應繼續。 | 已用 `sc_79c` 和兩路靜音 DirectSound 緩衝區測試。尚未在任務中聽音確認。 |
| 3 | 從第 3、4 張光碟的實際進度啟動，確認值勤紀錄首幀、存檔名稱、呼號與返回後的任務。 | 第 1、2、4 張有實際讀檔紀錄，第 3 張只驗證過參數。 |
| 3 | 主終端機開啟轉場，分別試左鍵與自動略過電梯、進出艙室，確認劇情和對話仍正常。影片鑑賞室請另試聲音、跳轉和連播。 | 轉場觸發邏輯測試通過，鑑賞室已靜音連播兩次並核對畫面與中文字幕。 |
| 4 | 夥伴回報時記下平台、版本、任務、機型、輸入裝置、操作順序和畫面。若影片出錯，在重新啟動前保留副本的 `wc3w_en.log`。 | Windows 預覽版與 Beta 1 功能有差異。Apple 晶片 Mac 仍待 CrossOver 實機驗證。 |

**操作保持原樣。** 持續後燃按 Esc 下方的 `~` 鍵解除，無須 Shift。自動側滑按主鍵盤的 `/` 解除。按住型則放開 Tab、滑鼠右鍵或 Caps Lock。若無提示仍無法調速，記下「設定」與「航速」是否各自變動，再查按鍵狀態、控制器油門軸和任務限制。不要僅憑 1400 判定玩家誤按。

**另有一筆影片日誌待查。** 本機曾記錄 `sc_95` 分支 3 找不到 `sc_095d.mp4`。已比對 GOG、Steam 和試飛副本的 `Master_FMVs_Upscaled`，三處都只見 a、b、c。尚未確認實際劇情影響。若能重現，先核對場景分支與原版回退流程。這與玩家已確認恢復的 `sc_084` 艦橋影片分開追蹤。

## 已完成與程式入口

| 範圍 | 狀態及定位 |
|---|---|
| 系列譯名 | [譯名表](translations/zh-TW/glossary.tsv) 與[採用原則](translations/zh-TW/README.md#系列譯名)以 WC1 正體中文版對照表為優先，三代台灣手冊補充。人物身分與軍階依三代原文，Temblor Bomb 沿用「震波彈」。本輪修訂 41 部影片的 60 則字幕，時間碼未變。 |
| 字幕與字型 | [P10 校稿](reports/phase-10.md) 相對 P9 `bdf5942` 修訂 89 段、133 則，總計 370 段、2,510 則。兩套字型從副本的 `zh-TW\fonts` 載入，來源與雜湊列於 [typography.json](config/typography.json)。 |
| 啟動器 | [Windows 原始碼](src/launcher) 與 [試裝紀錄](reports/beta-launcher.md)。飛行設定寫入副本 `wc3w_en_ingame.ini`，通話背景預設 55% 不透明度。Mitchell 只套用本次啟動。 |
| 座艙與選單 | [P11 測試紀錄](reports/phase-11.md) 涵蓋 Alt+O 按住按鈕、離開提示避讓、米契爾呼號與艦內轉場。航速提示和自動降落通訊處理在 [FlightText.cpp](src/text/FlightText.cpp)，提示文案和排版在 [FlightText.h](src/text/FlightText.h)。 |
| 影片與通訊 | 玩家已確認艦橋影片、通訊換字及片尾字幕殘留修正。含 `sc_141` 在內的八段通訊校時在 [flight.py](tools/flight.py)，播放器交接在 [prepare_ship.py](tools/prepare_ship.py)。通訊語音可由 WC3 單獨播放，停止 VLC 並不足以消音。 |

## 重建與驗證

從乾淨工作區開始時，按 [P1](reports/phase-1.md) 產生 `build/p1/candidates.jsonl`，依 [P3](reports/phase-3.md) 準備固定版本的 wc3enh、libvlcpp、VLC 3.0.21 Win32 SDK、原版遊戲與字型。只在首次建立副本時執行 `python tools/stage_ship.py "原版路徑\Kilrathi_Saga"`。開發工具使用 Windows、Visual Studio x86 C++、Windows SDK、.NET Framework、Python 3.12、Pillow 與 fontTools。

已有副本時，在專案根目錄執行下列命令。完整建置會重新產生 `build/p3/src`、測試 DLL、同步字幕並重建啟動器內嵌清單。修改請放在 `src`、`tools` 或 `translations`。只替換 DLL 會使啟動器的雜湊檢查失敗。

```powershell
.\tools\build_ship.cmd
python tools/check_portable_fonts.py
python tools/check_movies.py
python tools/review_movies.py bdf5942
```

本機已通過 1,277 個飛行文字鍵、40 組儀表樣本、字幕與字型檢查。P12 的 GOG、Steam 乾淨副本均通過 [啟動器測試](tools/CheckLauncher.cs)。獨立副本從 36 筆手動存檔選出第 4 張光碟進度，實際載入 `SCEN0043` 和值勤紀錄。日常副本更新前後共 40 個存檔、索引及 INI 的雜湊一致。舊執行檔和 DLL 備份在本機 `build/p12/before-p12-20261221-160804`。專案內的 [飛行回歸測試](tools/check_flight.cpp) 可隨建置重跑。

## 發版邊界

### Windows 1.0.0

僅製作預覽包時，最後一步改用 `python tools/package_windows.py --preview`。正式包已含輕量安裝及完整獨立安裝。

使用已完成建置的隔離副本 `build/p12`，並備妥 `output/pdf` 內含手把與飛行搖桿的 30 週年版速查卡。在獨立 PowerShell 工作階段執行以下命令。指南產生器需要 ReportLab、Pillow 和 Noto Sans TC 靜態字型。

```powershell
$env:WC3_P12_ISOLATED = '1'
python tools/build_launcher.py --check "GOG 安裝目錄\Kilrathi_Saga" --check "Steam 安裝目錄\Kilrathi_Saga"
python tools/build_player_guide.py "D:\git\Fonts\Noto_Sans_TC\static"
python tools/package_windows.py
```

兩平台皆通過獨立安裝、更新及回復、存檔往返、影片版本切換與鑑賞室測試。另從 ZIP 解壓至含中文及空格的新路徑，確認啟動器顯示 1.0.0、辨識兩份原版、預選 GOG，正常關閉後檔案未變。兩份 PDF 各四頁。打包程式會核對內嵌清單及 ZIP 內容，拒絕覆蓋同版號的不同檔案。

### Apple 晶片 Mac 1.0.0

建置分支 `build/mac-arm64-1.0.0`（`4632707`）只更新 Mac 原始碼、圖示及工作流程。[Actions 建置](https://github.com/pmanyeh/Wing-Commander-3-for-ZH/actions/runs/51019500076) 通過 arm64 編譯、模擬安裝、回復、設定與啟動參數測試。合包後已比對 App 內容及執行權限。限 macOS 13 以上，需 CrossOver。啟動器採本機簽章，尚未公證，完整遊戲流程待實機驗證。

使用與 Windows 相同的隔離副本。重建後若清單有變，須先同步 Swift 中的 SHA-256，再重新編譯。以下下載步驟只需在尚未取得該次產物時執行。

```powershell
gh run download 51019500076 -n MacHelper-arm64 -D build/production/mac-arm64
python tools/build_player_guide.py "D:\git\Fonts\Noto_Sans_TC\static" --mac
python tools/package_mac.py --helper build/production/mac-arm64/MacHelper.zip
```

### 先前版本

12 月 22 日已同步系列譯名至日常試飛副本。舊檔備份在 `build/p12/before-wc1-terms-20261222-105531/old`。更新後核對 377 個中文化檔案，37 個 WSG、3 個 INI 及 1 個 DAT 內容未變。獨立副本由「繼續遊戲」載入第四張光碟的 `SCEN0043` 與值勤紀錄，尚未實飛複核新譯名。

- **Beta 1**　Windows 與 Mac ZIP 在本機 `build/release`，已核對 `SHA256SUMS.txt`。保留這兩包、`build/p10/launcher.tsv` 與 `build/mac-arm64/MacHelper.zip`。遊戲原檔、存檔、SDK 和測試包均不入庫。
- **Windows 預覽**　完整建置後執行 `python tools/build_launcher.py --beta`，輸出至 `build/p12`。本機已產生 Windows 預覽 ZIP，未發布。[玩家說明](reports/beta-readme.txt)。
- **Mac P12**　當時僅在本機修改飛行與遊戲設定、Mitchell 及光碟參數。後續已併入 1.0.0 建置。先前的 [Mac 建置紀錄](reports/mac-compatibility.md) 留供參考。
