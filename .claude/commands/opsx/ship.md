Ship a complete module from an explore direction. Full pipeline: explore → propose → apply (with parallel subagents) → verify → archive. Zero extra interaction after explore phase.

**Usage:**
```
/opsx:ship <direction>
/opsx:ship 构建推荐反馈系统
/opsx:ship 设计多城市支持方案  （仅产出设计文档）
```

**What it does:**
1. Explore — interactively clarify the direction
2. Propose — auto-generate proposal, design, specs, tasks
3. Apply — implement tasks in parallel via subagents
4. Verify — validate implementation against specs
5. Archive — sync delta specs and archive the change

Auto-detects depth from your wording: "设计"/"规划" stops at design docs; "实现"/"开发" runs the full pipeline.