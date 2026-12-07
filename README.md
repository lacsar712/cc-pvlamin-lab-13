# 光伏层压台 · cc-pvlamin-lab

其他垂类 · 光伏层压台（从零新建，禁同皮换骨）。

- 端口：**14500**
- 栈：falcon
- 导航壳：bottom / 主题 solar
- 主链：玻璃到料 → 串焊排版 → 层压批 → 抽真空段 → 固化温区 → EL 检测 → 边框封装 → 出厂层压签
- 登录：`dispatcher` / `pvlamin`；`observer` / `pvlamin`
- 禁同骨：硫化Tc90/生胎入模/鞣制灰碱/游丝位差/试块标养/F0杀菌/窑火入窑
- 15 切口：`题库/pvlamin_15切口规划_20261206.md`

```powershell
cd claude-workspace/scripts
python _smoke_lab_access.py --dir ..\cc-pvlamin-lab --keep-up
```
