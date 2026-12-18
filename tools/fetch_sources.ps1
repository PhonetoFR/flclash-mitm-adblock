# 重新下载构建所需的原始过滤器（体积约 13 MB，未随仓库分发）

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$dst = Join-Path $root 'sources'
New-Item -ItemType Directory -Force -Path $dst | Out-Null

$items = @(
    @{ u = 'https://adguardteam.github.io/HostlistsRegistry/assets/filter_1.txt'; f = 'adguard_dns_filter_1.txt' },
    @{ u = 'https://raw.githubusercontent.com/AdguardTeam/FiltersRegistry/master/filters/filter_2_Base/filter.txt'; f = 'adguard_base_filter_2.txt' },
    @{ u = 'https://pgl.yoyo.org/adservers/serverlist.php?hostformat=hosts&showintro=0&mimetype=plaintext'; f = 'pgl_yoyo_hosts.txt' },
    @{ u = 'https://adaway.org/hosts.txt'; f = 'adaway_hosts.txt' }
)

foreach ($i in $items) {
    $out = Join-Path $dst $i.f
    curl.exe -sS -L --max-time 180 -o $out $i.u
    '{0,-32} {1,10} bytes' -f $i.f, (Get-Item $out).Length
}

Write-Host '完成。现在可以运行: python tools/build_module.py'
