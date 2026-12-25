# ============================================================
# ReJob — Windows PowerShell 一键初始化脚本
# 用法:
#   .\setup.ps1                  # 初始化本地运行环境（若已克隆到全局 plugins\rejob 目录则直接生效）
#   .\setup.ps1 -InstallPlugin   # 同时安装为 Antigravity 全局插件（可在插件面板看到 ReJob）
# ============================================================
param(
    [switch]$InstallPlugin
)

$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Split-Path -Parent $MyInvocation.MyCommand.Path)).Path
Set-Location $Root

Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "  ReJob — 本地求职全流程助手 初始化" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan

Write-Host "`n[1/4] 检查 Python 与安装依赖..." -ForegroundColor Yellow
python --version
python -m pip install -r requirements.txt -q

Write-Host "`n[2/4] 初始化本地数据目录..." -ForegroundColor Yellow
$dirs = @(
    "data\position\raw\evidence",
    "data\position\processed",
    "data\position\output",
    "data\enterprise\raw\qualification_lists",
    "data\enterprise\processed",
    "data\enterprise\output",
    "data\vet\evidence",
    "data\interview"
)
foreach ($d in $dirs) {
    New-Item -ItemType Directory -Force -Path $d | Out-Null
}
if (-not (Test-Path "data\profile.yaml")) {
    Copy-Item "profile.example.yaml" "data\profile.yaml"
    Write-Host "  已生成个人档案模板: data\profile.yaml（已加入 .gitignore，按需填写即可）" -ForegroundColor Green
}

Write-Host "`n[3/4] 运行 5 条管线全量自检..." -ForegroundColor Yellow
python scripts/pipeline/pipeline.py self-test

if ($InstallPlugin) {
    Write-Host "`n[可选] 安装为 Antigravity 全局插件..." -ForegroundColor Yellow
    $PluginDst = [System.IO.Path]::GetFullPath((Join-Path $env:USERPROFILE ".gemini\config\plugins\rejob"))
    $NormRoot = [System.IO.Path]::GetFullPath($Root).TrimEnd('\')
    $NormDst = $PluginDst.TrimEnd('\')
    if ($NormRoot -ieq $NormDst) {
        Write-Host "  当前目录已是 Antigravity 全局插件目录，无需重复复制！" -ForegroundColor Green
    } else {
        New-Item -ItemType Directory -Force -Path "$PluginDst\skills\rejob\references","$PluginDst\assets","$PluginDst\scripts" | Out-Null
        Copy-Item "plugin.json" "$PluginDst\plugin.json" -Force
        Copy-Item "assets\logo.svg" "$PluginDst\assets\logo.svg" -Force
        Copy-Item "skills\rejob\SKILL.md" "$PluginDst\skills\rejob\SKILL.md" -Force
        Copy-Item "skills\rejob\references\*" "$PluginDst\skills\rejob\references\" -Force
        Copy-Item "scripts\*" "$PluginDst\scripts\" -Recurse -Force
        foreach ($f in @("README.md","LICENSE","config.yaml","profile.example.yaml","requirements.txt")) {
            Copy-Item $f "$PluginDst\$f" -Force
        }
        Write-Host "  已安装到: $PluginDst（刷新或重启 Antigravity 后即可在「插件」列表看到 ReJob）" -ForegroundColor Green
    }
}

Write-Host "`n[4/4] 初始化完成！" -ForegroundColor Green
Write-Host "  用 Antigravity 打开本目录（或开启全局插件 ReJob）即可开始：" -ForegroundColor White
Write-Host "  - 「用 rejob 帮我在 XX 城市找 XX 岗位」" -ForegroundColor Gray
Write-Host "  - 「帮我用天眼查/企查查查一下 XX 公司靠不靠谱」" -ForegroundColor Gray
Write-Host "  - 「我约了 XX 公司 XX 岗位面试，该怎么准备、会问什么问题？」" -ForegroundColor Gray
