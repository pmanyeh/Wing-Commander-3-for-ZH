import AppKit
import Darwin

func ask(_ title: String, _ info: String, _ buttons: [String]) -> Int {
    let alert = NSAlert()
    alert.messageText = title
    alert.informativeText = info
    for name in buttons { alert.addButton(withTitle: name) }
    return alert.runModal().rawValue - NSApplication.ModalResponse.alertFirstButtonReturn.rawValue
}

func choose(_ title: String, at start: URL, directory: Bool = true) -> URL? {
    let panel = NSOpenPanel()
    panel.message = title
    panel.canChooseDirectories = directory
    panel.canChooseFiles = !directory
    panel.canCreateDirectories = false
    panel.directoryURL = start
    return panel.runModal() == .OK ? panel.url : nil
}

func copying(_ title: String, perform: ((Double) -> Void) throws -> Void) rethrows {
    let wait = NSAlert()
    wait.messageText = title
    wait.informativeText = "請稍候，首次安裝可能需要幾分鐘。"
    let bar = NSProgressIndicator(frame: NSRect(x: 0, y: 0, width: 300, height: 14))
    bar.isIndeterminate = false
    bar.maxValue = 1
    wait.accessoryView = bar
    wait.layout()
    wait.window.center()
    wait.window.makeKeyAndOrderFront(nil)
    defer { wait.window.orderOut(nil) }
    try perform {
        bar.doubleValue = $0
        wait.window.displayIfNeeded()
        _ = RunLoop.current.run(mode: .default, before: Date(timeIntervalSinceNow: 0.002))
    }
}

func settings(_ game: URL, from source: URL?, inventory: Inventory) throws {
    let main = game.appendingPathComponent("wc3w_en.ini")
    let player = game.appendingPathComponent("wc3w_en_ingame.ini")
    let original = try Data(contentsOf: main)
    var base = Profile(original)
    let playerData = try Data(contentsOf: player)
    var local = Profile(playerData)
    let controls = game.appendingPathComponent("SFOSAVED.DAT")
    let initialDevice = (try? Data(contentsOf: controls)).flatMap(flightDevice)
    let dialog = NSAlert()
    dialog.messageText = "飛行與遊戲設定"
    dialog.informativeText = "請先關閉遊戲。艦內轉場只涵蓋電梯及進出艙室，使用點擊略過時請在遊戲內開啟轉場。"
    let view = NSView(frame: NSRect(x: 0,y: 0,width: 385,height: 476))
    var y: CGFloat = 446
    let movies = NSPopUpButton(frame: NSRect(x: 0,y: y,width: 365,height: 27),pullsDown: false)
    movies.addItems(withTitles: ["影片版本　母帶升頻版（Upscaled，預設）","影片版本　原始母帶版（Source）"])
    movies.selectItem(at: local.read("WC3_ZH","SOURCE_FMVS",0) == 1 ? 1 : 0)
    view.addSubview(movies)
    y -= 32
    let device = NSPopUpButton(frame: NSRect(x: 0,y: y,width: 365,height: 27),pullsDown: false)
    device.addItems(withTitles: ["操控裝置　鍵盤","操控裝置　滑鼠","操控裝置　搖桿／手把"])
    if initialDevice == nil {
        device.addItem(withTitle: "操控裝置　請在遊戲中按 Alt＋O 設定")
        device.isEnabled = false
    }
    device.selectItem(at: initialDevice ?? 3)
    view.addSubview(device)
    y -= 32
    var fields: [(NSSlider,String,String)] = []
    for (title,section,key,low,high,initial) in [
        ("通訊底色不透明度 %","WC3_ZH","RADIO_OPACITY",0,100,55),
        ("滑鼠死區","MOUSE","DEAD_ZONE",0,10,2),
        ("搖桿死區","MAIN","DEAD_ZONE",0,10,2),
        ("滑鼠轉向行程 %","MOUSE","AXIS_LIMIT_PERCENTAGE",10,100,100),
        ("相對移動靈敏度 %","WC3_ZH","MOUSE_SENSITIVITY",25,200,100)] {
        let label = NSTextField(labelWithString: title)
        label.frame = NSRect(x: 0,y: y,width: 147,height: 24)
        let slider = NSSlider(value: Double(local.read(section,key,base.read(section,key,initial))),
                              minValue: Double(low),maxValue: Double(high),target: nil,action: nil)
        slider.frame = NSRect(x: 147,y: y,width: 187,height: 24)
        let n = NSTextField(labelWithString: "")
        n.frame = NSRect(x: 340,y: y,width: 45,height: 24)
        let fmt = NumberFormatter()
        fmt.maximumFractionDigits = 0
        n.formatter = fmt
        n.bind(.value,to: slider,withKeyPath: "doubleValue",options: nil)
        view.addSubview(label); view.addSubview(slider); view.addSubview(n)
        fields.append((slider,section,key))
        y -= 32
    }
    let mode = NSPopUpButton(frame: NSRect(x: 0,y: y,width: 365,height: 27),pullsDown: false)
    mode.addItems(withTitles: ["艦內轉場沿用遊戲設定","滑鼠左鍵略過艦內轉場","自動略過艦內轉場"])
    mode.selectItem(at: min(2,max(0,local.read("WC3_ZH","TRANSIT",0))))
    view.addSubview(mode)
    var toggles: [(NSButton,String,String,Bool)] = []
    for (title,section,key,global,initial) in [
        ("滑鼠相對移動（FPS，忽略滑鼠死區與行程）","WC3_ZH","RELATIVE_MOUSE",false,0),
        ("反轉滑鼠 Y 軸","MOUSE","INVERT_Y_AXIS",false,0),
        ("啟動時使用全螢幕","MAIN","WINDOWED",false,1),
        ("只在遊戲視窗停用輸入法","WC3_ZH","DISABLE_IME",false,1),
        ("平滑放大艦內介面","MAIN","ENABLE_LINEAR_UPSCALING_GUI",true,1),
        ("平滑放大座艙與儀表","MAIN","ENABLE_LINEAR_UPSCALING_COCKPIT_HUD",true,1),
        ("使用增強版音樂播放","MAIN","ENABLE_MUSIC_ENHANCEMENTS",true,1)] {
        y -= 30
        let button = NSButton(checkboxWithTitle: title,target: nil,action: nil)
        button.frame = NSRect(x: 0,y: y,width: 365,height: 25)
        let value = base.read(section,key,initial)
        let enabled = (global ? value : local.read(section,key,value)) == 1
        button.state = enabled != (key == "WINDOWED") ? .on : .off
        if source == nil && key == "ENABLE_MUSIC_ENHANCEMENTS" {
            button.title = "使用增強版音樂播放（Wine 版停用）"
            button.state = .off
            button.isEnabled = false
        }
        view.addSubview(button)
        toggles.append((button,section,key,global))
    }
    dialog.accessoryView = view
    dialog.addButton(withTitle: "套用設定")
    dialog.addButton(withTitle: "取消")
    guard dialog.runModal() == .alertFirstButtonReturn else { return }
    if movies.indexOfSelectedItem == 1 {
        if !fm.fileExists(atPath: game.appendingPathComponent(sourceFolder).path) {
            var input = source
            if input == nil {
                guard var selected = choose("選擇含 Master_FMVs_Source 的原版遊戲資料夾",at:fm.homeDirectoryForCurrentUser) else { return }
                if fm.fileExists(atPath:selected.appendingPathComponent("Kilrathi_Saga/Master_FMVs_Source").path) {
                    selected = selected.appendingPathComponent("Kilrathi_Saga")
                }
                input = selected
            }
            guard let source = input else { return }
            guard ask("匯入原始母帶影片？","請預留 6 GB。影片來自\n\(source.path)",["匯入","取消"]) == 0 else { return }
            try copying("正在複製並驗證原始母帶影片") { progress in
                try inventory.installFilms(source,into: game,progress: progress)
            }
        }
        try inventory.checkFilms(game)
    }
    local.set("WC3_ZH","SOURCE_FMVS",movies.indexOfSelectedItem)
    for (slider,section,key) in fields { local.set(section,key,Int(slider.doubleValue.rounded())) }
    for (button,section,key,global) in toggles {
        let value = (button.state == .on) != (key == "WINDOWED") ? 1 : 0
        if global { base.set(section,key,value) }
        else { local.set(section,key,value) }
    }
    local.set("WC3_ZH","TRANSIT",mode.indexOfSelectedItem)
    var updated: Data?
    if let initial = initialDevice, initial != device.indexOfSelectedItem {
        let latest = try Data(contentsOf: controls)
        guard flightDevice(latest) == initial else { throw Problem("操控裝置已變更，請重新開啟設定。") }
        updated = try selectDevice(latest,device.indexOfSelectedItem)
    }
    try base.data.write(to: main,options: .atomic)
    do {
        try local.data.write(to: player,options: .atomic)
        do { try updated?.write(to: controls,options: .atomic) }
        catch { try playerData.write(to: player,options: .atomic); throw error }
    }
    catch { try original.write(to: main,options: .atomic); throw error }
}

func runCrossOver() throws {
    let wine = "Contents/SharedSupport/CrossOver/bin/wine"
    let homes = [URL(fileURLWithPath: "/Applications"), fm.homeDirectoryForCurrentUser.appendingPathComponent("Applications")]
    guard let runner = homes.map({ $0.appendingPathComponent("CrossOver.app/" + wine) })
        .first(where: { fm.isExecutableFile(atPath: $0.path) }) else {
        throw Problem("找不到 CrossOver.app。請先在「應用程式」安裝 CrossOver，並在容器內試跑 Windows 30 週年版原作。")
    }
    var kit = Bundle.main.bundleURL.deletingLastPathComponent()
    if !fm.fileExists(atPath: kit.appendingPathComponent("Files.tsv").path) {
        guard let selected = choose("請選擇解壓縮後含 Files.tsv 和 Patch 的資料夾", at: fm.homeDirectoryForCurrentUser) else { return }
        kit = selected
    }
    let inventory = try Inventory(kit.appendingPathComponent("Files.tsv"))
    let bottles = fm.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/CrossOver/Bottles")
    let prefs = UserDefaults.standard
    let last = prefs.url(forKey: "original")
    guard var source = choose("請選擇 CrossOver 容器中的原版 Kilrathi_Saga 資料夾",
                              at: last?.deletingLastPathComponent() ?? bottles) else { return }
    if fm.fileExists(atPath: source.appendingPathComponent("Kilrathi_Saga/WC3W.EXE").path) {
        source = source.appendingPathComponent("Kilrathi_Saga")
    }
    let drive = try bottleDrive(source)
    let bottle = drive.deletingLastPathComponent().lastPathComponent
    let game = drive.appendingPathComponent(folder)
    if !fm.fileExists(atPath: game.path) {
        guard ask("建立《銀河飛將 3》中文副本？",
                  "容器「\(bottle)」\n\(game.path)\n\n請預留 8 GB。原版與原有存檔會保留在原處，不會自動匯入舊存檔。",
                  ["建立副本","取消"]) == 0 else { return }
        try copying("正在核對並複製遊戲") { progress in
            _ = try inventory.install(source,patchRoot: kit.appendingPathComponent("Patch"),drive: drive,progress: progress)
        }
    } else {
        try inventory.check(game)
    }
    prefs.set(source, forKey: "original")
    try gameMenu(game,source:source,inventory:inventory,runner:runner,bottle:bottle)
}

func wineInstall(_ kit: WineKit) throws -> Bool {
    try kit.requireIdle()
    let choice = ask(kit.installed ? "重新安裝 Wine 副本" : "安裝 Wine 版",
        "請確認套件來自可信任的來源。將執行下列安裝腳本，並下載 Wine、DXMT 與中文化。\n\(kit.installer.path)\n\n遊戲資料夾請預留 13 GB，GOG 離線安裝檔請預留 28 GB。重裝前請備份存檔。",
        ["選擇遊戲資料夾","選擇 GOG 安裝檔","取消"])
    guard choice == 0 || choice == 1,
          let selected = choose(choice == 0 ? "選擇原版的 Kilrathi_Saga 或上一層資料夾" : "選擇 GOG 的 setup 檔案，請將 .bin 放在同一層",
                                at: fm.homeDirectoryForCurrentUser, directory: choice == 0) else { return false }
    let process = Process()
    process.executableURL = URL(fileURLWithPath: "/bin/bash")
    process.arguments = [kit.installer.path, "--source", selected.path]
    process.currentDirectoryURL = kit.root
    var env = ProcessInfo.processInfo.environment
    env["WC3_GUI"] = "1"
    env["PATH"] = "/usr/bin:/bin:/usr/sbin:/sbin"
    process.environment = env
    let log = kit.root.appendingPathComponent("安裝紀錄.log")
    try Data().write(to: log, options: .atomic)
    let output = try FileHandle(forWritingTo: log)
    defer { try? output.close() }
    process.standardOutput = output
    process.standardError = output
    let wait = NSAlert()
    wait.messageText = "正在準備 Wine 遊戲環境"
    wait.informativeText = "請留意系統與安裝程式的確認視窗。下載和驗證需要幾分鐘。\n\(log.path)"
    let bar = NSProgressIndicator(frame: NSRect(x: 0, y: 0, width: 340, height: 14))
    bar.isIndeterminate = true
    bar.startAnimation(nil)
    wait.accessoryView = bar
    wait.layout()
    wait.window.center()
    wait.window.makeKeyAndOrderFront(nil)
    defer { wait.window.orderOut(nil) }
    try process.run()
    while process.isRunning { _ = RunLoop.current.run(mode: .default, before: Date(timeIntervalSinceNow: 0.15)) }
    guard process.terminationStatus == 0 else {
        throw Problem("安裝未完成。請查看安裝紀錄，分享前請遮住個人資訊。\n\(log.path)")
    }
    return kit.installed
}

func winePlay(_ kit: WineKit, game: URL, args: [String]) throws {
    let task = try kit.process("wine", at: game, args: args)
    let server = try kit.process("wineserver", at: game, args: ["-w"])
    try kit.requireIdle()
    try fm.createDirectory(at: kit.lock, withIntermediateDirectories: false)
    defer { _ = rmdir(kit.lock.path) }
    let log = kit.root.appendingPathComponent("遊戲紀錄.log")
    try Data().write(to: log, options: .atomic)
    let output = try FileHandle(forWritingTo: log)
    defer { try? output.close() }
    for child in [task,server] {
        child.standardOutput = output
        child.standardError = output
        try child.run()
        while child.isRunning { _ = RunLoop.current.run(mode: .default, before: Date(timeIntervalSinceNow: 0.2)) }
    }
    if task.terminationStatus != 0 {
        throw Problem("Wine 回傳 \(task.terminationStatus)。請查看遊戲紀錄。\n\(log.path)")
    }
}

func runWine(_ home: URL) throws {
    guard #available(macOS 15, *) else { throw Problem("Wine 版需要 macOS 15 以上。") }
    let prefs = UserDefaults.standard
    var kit = WineKit(root: home)
    if !kit.available, let saved = prefs.url(forKey: "wineKit") { kit = WineKit(root: saved) }
    while true {
        let pick = kit.available ? ask("Wine（免 CrossOver）",
            "\(kit.root.path)\n\n" + (kit.installed ? "使用 \(kit.game.lastPathComponent) 內的存檔與設定。" : "首次執行請先安裝。也可選擇先前已安裝的 Wine 套件。"),
            [kit.installed ? "進入遊戲選單" : "安裝遊戲","選擇其他 Wine 套件","取消"]) : 1
        if pick == 1 {
            guard let selected = choose("選擇可信任的 Wine 安裝包資料夾，內含 1_安裝.command 和 runtime",at: home) else { return }
            kit = WineKit(root: selected)
            guard kit.available else { throw Problem("找不到 Wine 安裝程式和 runtime，請選完整的 Wine 套件資料夾。") }
            continue
        }
        guard pick == 0 else { return }
        try kit.requireIdle()
        if !kit.installed {
            guard try wineInstall(kit) else { return }
        }
        prefs.set(kit.root,forKey:"wineKit")
        let inventory: Inventory
        do {
            inventory = try kit.inventory()
            try inventory.check(kit.game)
        } catch {
            let option = ask("Wine 副本需要檢查",error.localizedDescription,["關閉","開啟資料夾","重新安裝"])
            if option == 1 { NSWorkspace.shared.open(kit.root) }
            guard option == 2, try wineInstall(kit) else { return }
            continue
        }
        try gameMenu(kit.game,source:nil,inventory:inventory,wine:kit)
        return
    }
}

func gameMenu(_ game: URL, source: URL?, inventory: Inventory, wine: WineKit? = nil,
              runner: URL? = nil, bottle: String? = nil) throws {
    let cheat = NSButton(checkboxWithTitle: "啟用 Mitchell 密技（僅限本次）",target: nil,action: nil)
    cheat.sizeToFit()
    while true {
        try wine?.requireIdle()
        let menu = NSAlert()
        menu.messageText = "《銀河飛將 III》正體中文版 1.0.1"
        let mode = bottle.map { "CrossOver 容器「\($0)」" } ?? "Wine  ·  \(game.lastPathComponent)"
        menu.informativeText = "\(mode)\n請先關閉遊戲，再調整設定或啟動。"
        menu.accessoryView = cheat
        var names = ["開始新遊戲","讀取存檔","開啟副本","飛行與遊戲設定"]
        if wine != nil { names += ["啟動英文版","重新安裝"] }
        for title in names + ["離開"] { menu.addButton(withTitle: title) }
        let action = menu.runModal().rawValue - NSApplication.ModalResponse.alertFirstButtonReturn.rawValue
        guard names.indices.contains(action) else { return }
        if action == 2 { NSWorkspace.shared.open(game); continue }
        if action == 3 {
            if let kit = wine {
                try kit.requireIdle()
                try fm.createDirectory(at:kit.lock,withIntermediateDirectories:false)
                defer { _ = rmdir(kit.lock.path) }
                try settings(game,from:nil,inventory:inventory)
            } else {
                try settings(game,from:source,inventory:inventory)
            }
            continue
        }
        if let kit = wine {
            if action == 4 {
                try verify(kit.english.appendingPathComponent("WC3W.EXE"),inventory.game["WC3W.EXE"]!)
                try verify(kit.english.appendingPathComponent("wc3en.dll"),inventory.game["wc3en.dll"]!)
                try winePlay(kit,game:kit.english,args:launchArguments(bottle:nil,slot:nil,disc:1,mitchell:false))
                return
            }
            if action == 5 {
                if try wineInstall(kit) { try inventory.check(kit.game) }
                return
            }
        }
        var slot: Int?
        var disc = 1
        if action == 1 {
            guard let save = choose("選擇 00000000.WSG 至 00000099.WSG 的手動存檔", at: game, directory: false) else { continue }
            let name = save.lastPathComponent.uppercased()
            guard save.deletingLastPathComponent().resolvingSymlinksInPath().path == game.resolvingSymlinksInPath().path,
                  name.range(of: #"^000000[0-9]{2}\.WSG$"#, options: .regularExpression) != nil,
                  let number = Int(name.prefix(8)), let size = try save.resourceValues(forKeys: [.fileSizeKey]).fileSize,
                  size > 28, size <= 1048576 else { throw Problem("請選擇中文副本中的手動存檔，略過 WSG_NDX.WSG 和任務暫存。") }
            slot = number
            disc = try saveDisc(Data(contentsOf: save))
        }
        let local = Profile(try Data(contentsOf: game.appendingPathComponent("wc3w_en_ingame.ini")))
        let useSource = local.read("WC3_ZH","SOURCE_FMVS",0) == 1
        if useSource { try inventory.checkFilms(game) }
        let args = launchArguments(bottle:bottle,slot:slot,disc:disc,mitchell:cheat.state == .on,sourceMovies:useSource)
        if let kit = wine { try winePlay(kit,game:game,args:args); return }
        let process = Process()
        process.executableURL = runner
        process.currentDirectoryURL = game
        process.arguments = args
        try process.run()
        for _ in 0..<20 where process.isRunning { Thread.sleep(forTimeInterval: 0.1) }
        if !process.isRunning && process.terminationStatus != 0 {
            throw Problem("CrossOver 回傳 \(process.terminationStatus)。請依 README.txt 的手動啟動方式測試。")
        }
        return
    }
}

func run() throws {
    let home = Bundle.main.bundleURL.deletingLastPathComponent()
    let preferWine = WineKit(root:home).available
    let options = preferWine ? ["Wine（免費）","CrossOver"] : ["CrossOver","Wine（免費）"]
    let choice = ask("《銀河飛將 III》正體中文版 1.0.1","選擇執行環境。兩種模式各自保留遊戲副本、設定與存檔。",options+["離開"])
    guard options.indices.contains(choice) else { return }
    if options[choice] == "CrossOver" { try runCrossOver() }
    else { try runWine(home) }
}


let app = NSApplication.shared
app.setActivationPolicy(.regular)
app.activate(ignoringOtherApps: true)
do { try run() }
catch { _ = ask("無法完成操作", error.localizedDescription, ["關閉"]) }
