# Apple 晶片 Mac 的 Wine 測試包

感謝 [IsleFan 的 PR #1](https://github.com/pmanyeh/Wing-Commander-3-for-ZH/pull/1) 提供原始安裝方案、Wine 相容性修正與 M5 Max 測試紀錄。此版本與 CrossOver 版分開安裝，仍待 Mac 實機驗證。

## 共用 Mac 啟動器

兩份套件使用同一個原生 `WC3-ZH.app`。選 Wine 後可直接安裝、開始新遊戲、讀取存檔、開啟副本、設定操控與影片、執行英文版或重裝。選 CrossOver 時沿用原有容器流程。兩種模式分別驗證檔案並保留各自的存檔。

已安裝 Wine 的玩家可選「選擇其他 Wine 套件」，指定原本含 `prefix` 和 `runtime` 的 1.0.0 或 1.0.1 套件目錄。不需要搬移副本。Wine 模式維持停用增強音樂，選用原始母帶影片時須另備含 Master_FMVs_Source 的原版資料夾。

## 給試玩者

需要 Apple 晶片、macOS 15 以上、Rosetta 2、APFS 磁碟及自備的 Windows 30 週年版。建議預留 13 GB，使用 GOG 離線安裝檔時預留 28 GB。取得測試 ZIP 後先比對發行頁的 SHA-256，解壓縮到新的獨立資料夾，開啟隨附的「安裝與使用說明.html」。請勿用舊版單一腳本覆蓋新版。

首次安裝從上游取得 Wine、Wine Staging、DXMT 與中文化，選擇離線安裝檔時另下載 innoextract。所有下載先核對 SHA-256。可事先將相同檔名的原始壓縮檔放入「下載項目」。[來源及授權說明](package/runtime/licenses/README.txt)

### 發布後請協助測試

- 記錄機型、macOS、商店、來源類型、測試包 SHA-256，以及首次啟動的 macOS 提示。請勿停用系統安全功能。
- 在空資料夾安裝，分別啟動中英文版。確認任務簡報、字幕、控制器、聲音及按鍵。確認原始遊戲檔案沒有改變。
- 兩版分別建立不同進度，退出後重開讀取。備份後在同一資料夾重新安裝，再確認進度、索引與控制器設定。
- 試飛途中播放通訊、進出大氣層、切入劇情影片，分別測試全螢幕與視窗切換。請區分卡住、黑畫面、直接退出，記錄發生前最後一個動作。
- 發生問題時，重開前先保留終端機訊息與「遊戲紀錄.log」。請遮住個資，不要上傳遊戲或影片。

## 維護與建置

先將已核對的 CrossOver ZIP 放到 `build/release/<版本>/`。從專案根目錄執行以下指令，Python 3 建置可在 Windows 或 Mac 完成。

```sh
bash macos/test_install.sh
python3 macos/build_package.py
```

預設使用 1.0.1。新版本使用 `python3 macos/build_package.py <版本> <Mac原包SHA256> <修補後DLL的SHA256>`。先獨立檢查 DLL 兩處相容性修改，再提供核准的結果。若重新編譯後已移除這段執行階段程式碼，應一併移除安裝端修補與建置檢查。不要直接沿用舊雜湊。

輸出位於 `build/macos-package/`，包含 ZIP 與 .zip.sha256。包含相同的 Swift 啟動器、腳本和文件。加上 `--partner` 可產生另含本機 CrossOver ZIP 的試用包。發布時請保留相同版本的 CrossOver ZIP，Wine 安裝器會從該版本的 GitHub Release 下載。若只是改版安裝器，請標明所配對的中文化版本及測試包檢查碼。

## 技術紀錄

1.0.0 的 wc3en.dll 在檔案位移 0x58BF8、0x572DE 各有一處匹配。兩段特徵也分別出現在本機 MSVC 14.51.36231 x86 libconcrt.lib。上游 input.h 和 input_joystick.cpp 使用 concurrency::critical_section。這是後續移除相依性的調查方向，尚未驗證替換鎖的行為或 Mac 啟動結果。Windows 與 CrossOver 的 DLL 維持原樣。

Wine 副本預設關閉增強音樂。原作者測到的是切出全螢幕卡死，尚無法判定與其他平台的飛行轉影片閃退同源。
