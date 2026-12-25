# ============================================================
# ReJob — Windows PowerShell 一键初始化脚本
# 用法: .\setup.ps1
# ============================================================
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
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

Write-Host "`n[4/4] 初始化完成！" -ForegroundColor Green
Write-Host "  用 Antigravity 或 Claude Code 打开本目录即可开始：" -ForegroundColor White
Write-Host "  - 「用 rejob 帮我在 XX 城市找 XX 岗位」" -ForegroundColor Gray
Write-Host "  - 「帮我用天眼查/企查查查一下 XX 公司靠不靠谱」" -ForegroundColor Gray
Write-Host "  - 「我约了 XX 公司 XX 岗位面试，该怎么准备、会问什么问题？」" -ForegroundColor Gray
