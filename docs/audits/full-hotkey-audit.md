# Full Differential Hotkey Audit Report

- **Total live hotkey checks:** `1666` (`808.6s` across `6` workers)
- **Overall counts:** `{'PASS_EXACT': 1523, 'PASS_SKIP_DESTRUCTIVE': 43, 'FAIL_HANG': 9, 'FAIL_ERROR': 15, 'FAIL_BINDING': 58, 'FAIL_STATE': 17, 'PASS_SAME_ERR': 1}`
- **Total failures:** `99` across `60` root-cause clusters

## Breakdown by Mode & Keymap

| Mode & Group | Total | PASS_EXACT | PASS_SAME_ERR | PASS_SKIP | FAIL_CRASH | FAIL_HANG | FAIL_ERROR | FAIL_BINDING | FAIL_STATE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `gui:doom_leader` | 440 | 389 | 0 | 16 | 0 | 3 | 9 | 11 | 12 |
| `gui:evil_normal` | 116 | 98 | 0 | 2 | 0 | 0 | 0 | 15 | 1 |
| `nw:doom_leader` | 440 | 402 | 0 | 14 | 0 | 3 | 3 | 15 | 3 |
| `nw:evil_normal` | 116 | 98 | 0 | 2 | 0 | 0 | 1 | 15 | 0 |
| `nw:global` | 554 | 536 | 1 | 9 | 0 | 3 | 2 | 2 | 1 |

## Top Root-Cause Failure Clusters

1. **[FAIL_ERROR] ×5** — `Wrong type argument: stringp, nil`  
   Samples: `SPC c k` (nw), `K` (nw), `SPC n r d f` (gui), `SPC n r d b` (gui), `SPC g r` (gui)
2. **[FAIL_BINDING] ×4** — `bm_unbound:+evil/insert-newline-above`  
   Samples: `[ o` (nw), `[ SPC` (nw), `[ o` (gui), `[ SPC` (gui)
3. **[FAIL_BINDING] ×4** — `bm_unbound:previous-buffer`  
   Samples: `SPC b [` (nw), `[ b` (nw), `SPC b [` (gui), `[ b` (gui)
4. **[FAIL_ERROR] ×3** — `Wrong type argument: font-object, nil`  
   Samples: `SPC t c` (gui), `SPC s m` (gui), `SPC s j` (gui)
5. **[FAIL_BINDING] ×2** — `binding_diff:<crashed-or-hung>!=save-buffers-kill-terminal`  
   Samples: `SPC q q` (nw), `C-x C-c` (nw)
6. **[FAIL_BINDING] ×2** — `bm_unbound:+default/search-project`  
   Samples: `SPC /` (nw), `SPC /` (gui)
7. **[FAIL_BINDING] ×2** — `bm_unbound:+evil/previous-file`  
   Samples: `[ f` (nw), `[ f` (gui)
8. **[FAIL_BINDING] ×2** — `bm_unbound:+evil/previous-frame`  
   Samples: `[ F` (nw), `[ F` (gui)
9. **[FAIL_BINDING] ×2** — `bm_unbound:+evil:narrow-buffer`  
   Samples: `z n` (nw), `z n` (gui)
10. **[FAIL_BINDING] ×2** — `bm_unbound:+fold/close`  
   Samples: `z c` (nw), `z c` (gui)
11. **[FAIL_BINDING] ×2** — `bm_unbound:+fold/close-all`  
   Samples: `z m` (nw), `z m` (gui)
12. **[FAIL_BINDING] ×2** — `bm_unbound:+fold/open`  
   Samples: `z o` (nw), `z o` (gui)
13. **[FAIL_BINDING] ×2** — `bm_unbound:+fold/open-all`  
   Samples: `z r` (nw), `z r` (gui)
14. **[FAIL_BINDING] ×2** — `bm_unbound:+fold/open-rec`  
   Samples: `z O` (nw), `z O` (gui)
15. **[FAIL_BINDING] ×2** — `bm_unbound:+fold/toggle`  
   Samples: `z a` (nw), `z a` (gui)
16. **[FAIL_BINDING] ×2** — `bm_unbound:+vertico/switch-workspace-buffer`  
   Samples: `SPC b b` (nw), `SPC b b` (gui)
17. **[FAIL_BINDING] ×2** — `bm_unbound:+workspace/switch-left`  
   Samples: `[ w` (nw), `[ w` (gui)
18. **[FAIL_BINDING] ×2** — `bm_unbound:clone-indirect-buffer`  
   Samples: `SPC b c` (nw), `SPC b c` (gui)
19. **[FAIL_BINDING] ×2** — `bm_unbound:clone-indirect-buffer-other-window`  
   Samples: `SPC b C` (nw), `SPC b C` (gui)
20. **[FAIL_BINDING] ×2** — `bm_unbound:consult-bookmark`  
   Samples: `SPC RET` (nw), `SPC RET` (gui)
21. **[FAIL_BINDING] ×2** — `bm_unbound:consult-buffer`  
   Samples: `SPC b B` (nw), `SPC b B` (gui)
22. **[FAIL_BINDING] ×2** — `bm_unbound:doom/toggle-narrow-buffer`  
   Samples: `SPC b -` (nw), `SPC b -` (gui)
23. **[FAIL_BINDING] ×2** — `bm_unbound:evil-switch-to-windows-last-buffer`  
   Samples: `SPC TAB` (nw), `SPC TAB` (gui)
24. **[FAIL_BINDING] ×2** — `bm_unbound:ispell-word`  
   Samples: `z =` (nw), `z =` (gui)
25. **[FAIL_BINDING] ×2** — `bm_unbound:next-buffer`  
   Samples: `SPC b ]` (nw), `SPC b ]` (gui)
26. **[FAIL_BINDING] ×2** — `bm_unbound:projectile-find-file`  
   Samples: `SPC SPC` (nw), `SPC SPC` (gui)
27. **[FAIL_ERROR] ×2** — `Symbol's function definition is void: dired-read-dir-and-switches`  
   Samples: `SPC f d` (nw), `SPC f d` (gui)
28. **[FAIL_HANG] ×2** — `hang:SPC h d x`  
   Samples: `SPC h d x` (nw), `SPC h d x` (gui)
29. **[FAIL_HANG] ×2** — `hang:SPC h r e`  
   Samples: `SPC h r e` (nw), `SPC h r e` (gui)
30. **[FAIL_STATE] ×2** — `minibuf_not_opened:consult-imenu`  
   Samples: `SPC s i` (gui), `g O` (gui)
31. **[FAIL_STATE] ×2** — `minibuf_not_opened:org-roam-dailies-capture-today`  
   Samples: `SPC n r d T` (gui), `SPC n r d n` (gui)
32. **[FAIL_BINDING] ×1** — `binding_diff:<crashed-or-hung>!=+lookup/online`  
   Samples: `C-h O` (nw)
33. **[FAIL_BINDING] ×1** — `binding_diff:<crashed-or-hung>!=evil-quit-all-with-error-code`  
   Samples: `SPC q Q` (nw)
34. **[FAIL_BINDING] ×1** — `bm_unbound:<crashed-or-hung>`  
   Samples: `z N` (nw)
35. **[FAIL_BINDING] ×1** — `bm_unbound:doom/widen-indirectly-narrowed-buffer`  
   Samples: `z N` (gui)
36. **[FAIL_BINDING] ×1** — `bm_unbound:ibuffer`  
   Samples: `SPC b i` (nw)
37. **[FAIL_BINDING] ×1** — `bm_unbound:kill-current-buffer`  
   Samples: `SPC b d` (nw)
38. **[FAIL_ERROR] ×1** — `Args out of range`  
   Samples: `SPC n r r` (gui)
39. **[FAIL_ERROR] ×1** — `Args out of range: 0`  
   Samples: `C-x v h` (nw)
40. **[FAIL_ERROR] ×1** — `Invalid face: fixed-pitch-serif`  
   Samples: `SPC t b` (gui)
