# Hash check

Written by `security/hash_check.py`. Do not edit by hand.

Recorded 2026-11-25 13:17. 123 published files. This record leaves itself out.

## Check

```powershell
python security\hash_check.py              # everything
python security\hash_check.py --releases   # the release zips only
Get-FileHash downloads\ShimmyCAD-MCP-<version>.zip   # one zip, without Python
```

A match shows that a file is the one recorded here. It does not protect against someone who can change both the file and this record: compare with a copy you trust. Text files are hashed with Unix line endings; binary files byte for byte.

## Releases

| Version | Bytes | SHA-256 of the zip | Status |
|---|---|---|---|
| 0.2.1 | 1,105,368 | `0a6a05c1798739047c5a835704a4a183577d4081c19f9b4958005c9f87bc65cc` | kept |
| 0.2.0 | - | `28cc3c3723802ab85d4d71746a2e4ef485f48cd823c65ad55b3f35d85135dd13` | not retained |

`not retained`: the zip is no longer in `downloads/`. Its value stays here, so that a recovered copy can be checked.

## Folders

One value per folder, covering every published file below it. `.` is the whole project.

| Folder | Files | SHA-256 |
|---|---|---|
| `.` | 123 | `a287093eb467116522f00d65eb52ec4a19836c2bbdc95aea90cfcd73af12c125` |
| `Template` | 1 | `366889a728919802376ded653e9b1e4efd1f5f3f459b4259ef87d983860e7421` |
| `assets` | 7 | `cf9102606d0c6067d8dc6ba1d49d8143615f88e78967be87374901dad00358a3` |
| `assets/guide` | 7 | `cf9102606d0c6067d8dc6ba1d49d8143615f88e78967be87374901dad00358a3` |
| `docs` | 4 | `71686217151bfec61c444ddce07c63da239b8ba8e326ab9dc5023865338d0d1f` |
| `downloads` | 1 | `bfb75a194f84f77a0de475eaa46bbea71515ee85b2da847d2d292243a5c13f38` |
| `library` | 1 | `9773b352678237b2511c50a949f33aac86d330d975545bd52dbcc7b16a5d124d` |
| `packaging` | 5 | `e96c68da2dea751b9613f48cd45f7669e0dba77a11e1dd9e684f2748b39b1bb5` |
| `packaging/mcpb` | 3 | `277a9b7300f40761fef8712a8ac94ff8402db4e25b1cb831feefb09ca0844326` |
| `plugin` | 39 | `0e72c1939eda65b5b705f7a045ecf009dfb2f69b2836a3bf897df41a6e165b4b` |
| `plugin/ShimmyBridge` | 39 | `0e72c1939eda65b5b705f7a045ecf009dfb2f69b2836a3bf897df41a6e165b4b` |
| `research` | 1 | `49d92d986b18d6802a4e8e0e7503868fbeb3d82fbfa66046c586092c81e04a52` |
| `security` | 1 | `847f168e9bb84f810a2d23ce4b2dcd5dfb632c8e9b58ba4430f6099c5d192dbb` |
| `server` | 10 | `1e4ebbbfe06723302489d0c753678defb6ee1f96b10383f677a08e582f0af939` |
| `server/shimmy_acad` | 10 | `1e4ebbbfe06723302489d0c753678defb6ee1f96b10383f677a08e582f0af939` |
| `skills` | 5 | `09ede6f086866b53fa6a9c4362cae4091ad2e4145c42ab7b3e97611e29f48baf` |
| `skills/shimmycad-connect` | 1 | `c7d669b10a16b5f25afbdc73c0ecf05ca8b74d1ace34f05bbe477afd10b725d9` |
| `skills/shimmycad-drafting` | 1 | `a364c117fb87dae4ac6b1b68c6b385ca1f80b8dd28171f8ed61ffb18917339cf` |
| `skills/shimmycad-guide-build` | 1 | `e51272d176b5495b4a825d10ee1e0a5c2b0c2816a1131f58ff358febd384485f` |
| `skills/shimmycad-sheets-and-plot` | 1 | `9cd30f3f1d4ab05f1de495a8572d9578681d35b49f6c759922e2b37246b1bc31` |
| `tests` | 19 | `5e3676e656388a62fa02d5608db63f6b7424131c10c644a3e99605a90b2053a5` |
| `tests/fixtures` | 2 | `bb6bae7084bc0518d81c3bd7fb8346d945e882b36b7d2a54a4e534cd48ebbd07` |
| `tools` | 15 | `9c5720fccb97617c293cdf50c0aed352545319f38770b7fe3c337664e0e668f1` |

## Files

| Type | File | SHA-256 |
|---|---|---|
| file | `.gitattributes` | `8a3a331d5aa581eae49466fd7a12cc13431d88822e1b63ed1f87ccd70cb3cf21` |
| file | `.gitignore` | `78dd263e16725ba07bd4a3a58d096dd1afe0fd350ef920125a9e07fbc0625726` |
| file | `.nojekyll` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| file | `CHANGELOG.md` | `6f0c79649ec9c851179b5639bfe870afabdce77dd97eaed994c1115b7ec929b6` |
| file | `CLAUDE.md` | `b0af13a48deb72280fc73dd39c91dec2920204937f342c2dd8c930f74c3e91ad` |
| file | `LICENSE` | `2681afc33bc3738b98a3190cd2c9036cec989938b029ff50b53c782365d646cc` |
| file | `README.md` | `2fa64d65beb50ed7bb954d2ad882edf8820a5dfdce1a8ffc4ed51f3aa050bf5b` |
| file | `Releases.md` | `0a20a11379309b0df88e27d3fc944181d1d3b27251a7e3aafe5d7e168f33b4fa` |
| file | `SECURITY.md` | `a3f0e7b03bc03f1598231fb0d7b7fd533caa691eb6a975f807dec9be8f1a6868` |
| file | `Template/MCP Guide - Latest.pdf` | `8160df2a738dfb94e8441ad9251edc5c4b2f5d7303e965abfd2a07e0a7e0e078` |
| file | `assets/guide/page-1.png` | `9737164a2c9750bb62e29a6d7ad6e09b59f7cf18b8d4ee59b68832fdbd2d79e4` |
| file | `assets/guide/page-2.png` | `1c6a3379ad036673279070c405ce6f215d6bc70f84dbefa875157b2874de1848` |
| file | `assets/guide/page-3.png` | `586c8ace049366a5400d80ce0e229945329165849b1e0c7994b9fda8873fa7f7` |
| file | `assets/guide/page-4.png` | `005e1057c98801d31ad13f28e8cf04061c2fc776781298455939bc27eb66329d` |
| file | `assets/guide/page-5.png` | `03d8e2b9dfa631d54639a78fbba6418467d714149553d80cb21f12bbe44db460` |
| file | `assets/guide/page-6.png` | `f772cad852292ccf6aef33135a75cfdedaf565a5b906caf9453eff1e53922c9f` |
| file | `assets/guide/page-7.png` | `d7bf616783771fa755e841048163aed6126b2f5e858847691be9c6237fb1d715` |
| file | `docs/HISTORY.md` | `bfdc99c937079eb71685f619c732e5ef3e85acf6f8cad928d3f97f7eb8810283` |
| file | `docs/TOOLS.md` | `80b0ceb2c58e49248501338be1ddc6f8b777265e753beec737588adc67522744` |
| file | `docs/TROUBLESHOOTING.md` | `3f969c6259f00960646c931f18e8df25ca249718e8781f2e45b4f4b05d7fd495` |
| file | `docs/USER_GUIDE.md` | `d8576b11704b1e76a2c2a8463b7b0f95560ef0386b017496d148e491cf16238e` |
| file | `downloads/ShimmyCAD-MCP-0.2.1.zip` | `0a6a05c1798739047c5a835704a4a183577d4081c19f9b4958005c9f87bc65cc` |
| file | `index.html` | `cc9162eaffb0dbc9571c518007427736e41f8ca7cfe96c56f283c36bfd3a66d9` |
| file | `library/README.md` | `7de266b81369e69ced16fa7e6a681f268c5809cc422c94b6fe67e82f811eccf3` |
| file | `packaging/1 Install AutoCAD plugin.bat` | `bcda8da2ce661a674cad9415618ba5fb28c7a0f9783c100dc4e97ad2f8809a59` |
| file | `packaging/Uninstall AutoCAD plugin.bat` | `85b5430bd9dc68f646d5f38d302953554621610aee83ed067e184cfc2909f191` |
| file | `packaging/mcpb/manifest.json` | `4d07d5f467b50d24d6c9012401a457e2ec42037146d8c3aff9f15dbe638bfb8d` |
| file | `packaging/mcpb/pyproject.toml` | `f9fb562813803fb45bd79fe1a0caf1c52ed298f68d32c286b256f1fcf0de29d7` |
| file | `packaging/mcpb/run.py` | `fb8112d04aff9fceb11c8b22604e8136b169fa53aab2b48918ac3b74f101d74e` |
| file | `plugin/ShimmyBridge/BridgeServer.cs` | `97c5660888c88626d661a15ec7131e790fd5f79852e00ff72bcb5ffbca4a5d6d` |
| file | `plugin/ShimmyBridge/Handlers.Blocks.cs` | `1fbfd36e9a1486d08b2a000b6fff43a42b7ff6cfa6559c193438fc32b071bcc1` |
| file | `plugin/ShimmyBridge/Handlers.Build.cs` | `94990d30c6fdd7d39a1679b592e273dc37c83153f8669f42bcb9eb00a8f413d1` |
| file | `plugin/ShimmyBridge/Handlers.Build10.cs` | `f1bb137fdbefb4d0062d2c641d4d58796b8d9c369e6be0dba41199c69b0835e9` |
| file | `plugin/ShimmyBridge/Handlers.Build11.cs` | `a17c44307abbbaa8e7fae1bf9db0803f31fc08409e1103b6969d486a9580ed49` |
| file | `plugin/ShimmyBridge/Handlers.Build12.cs` | `da6a1a46cecf72ee2fb9ce978257f17f129d2f9318317b590e01abd4bfd0a6a7` |
| file | `plugin/ShimmyBridge/Handlers.Build13.cs` | `0be226410309c7340ea85cd26c83147963ae44a4a47b3dc166d848175c0ef67e` |
| file | `plugin/ShimmyBridge/Handlers.Build14.cs` | `f54cc282da6a766b07608fd2b92c657a16a809bae43b83fa00052b18e8512a34` |
| file | `plugin/ShimmyBridge/Handlers.Build15.cs` | `9ba1a2d2c11d58cb7ef776f1e500fe2d78da2ce80d57d95cc07f62ec37353adc` |
| file | `plugin/ShimmyBridge/Handlers.Build16.cs` | `ca94b948569eca61e645e932c3bb9d4c7e3908c9e6f51b652883e6a4fcf8c180` |
| file | `plugin/ShimmyBridge/Handlers.Build2.cs` | `2a4accf6399279ff1c15d1d1b6ffaa217daccb1649bf402828ab91d9351a13e3` |
| file | `plugin/ShimmyBridge/Handlers.Build3.cs` | `d9fe1215b1ff0a068ce5fc3c0712971e6d709bbdc97b78c47d216750d4edeb86` |
| file | `plugin/ShimmyBridge/Handlers.Build4.cs` | `a1cf6d150cf71e1543e09de46a8fbc3ade8ea16bb4901a251d03d179835d45a0` |
| file | `plugin/ShimmyBridge/Handlers.Build5.cs` | `9afb9b7173901f179c4105c63b68f246fa6e8c5ce0f052a5820a4a0791b37d93` |
| file | `plugin/ShimmyBridge/Handlers.Build6.cs` | `5ac0f4bbb6a87ab338a0a38a49fbf0f3eb6654169c3321b212897d05ca60f9b6` |
| file | `plugin/ShimmyBridge/Handlers.Build7.cs` | `a1c4bfea0e4772c3a379466c7db62224c99e6279379d9b7f6a575348e9647399` |
| file | `plugin/ShimmyBridge/Handlers.Build8.cs` | `38a8b6b01458c42bc9ed530d34ec47bc6b18a69e3ed156dea96a06143168b70d` |
| file | `plugin/ShimmyBridge/Handlers.Build9.cs` | `65b3d6dc9f5a7043a6f3b427f902f725c8f0bdd1caac4df824f3c201ce5c9a7b` |
| file | `plugin/ShimmyBridge/Handlers.Capability.cs` | `f8cbc2d3209438252995c0e413271a2edb541a11411d33e09451328f7051e3c0` |
| file | `plugin/ShimmyBridge/Handlers.ChangeText.cs` | `54333f7e66b536aa334143300572a2b13e79ad0d4f09f5dffa97556c75e3aff7` |
| file | `plugin/ShimmyBridge/Handlers.Commands.cs` | `2cd53f51c6d2742c9103550e38190376d63939a342bf78c7ec6b0c0cdfd9e7aa` |
| file | `plugin/ShimmyBridge/Handlers.Diagnostics.cs` | `380a67cd30cb32cd6f8a2982ae514c6ca1206e91dd8e2de485679a3831c42506` |
| file | `plugin/ShimmyBridge/Handlers.Edit.cs` | `b5c720beda7a3fe99cdecf9819507506fdae163ba9c6a1f4e98f03bedbd0286e` |
| file | `plugin/ShimmyBridge/Handlers.Geometry.cs` | `72b8edb2ee5b2917130984a1f92aaeab188b096686ef3712e5d3468473d1ba9b` |
| file | `plugin/ShimmyBridge/Handlers.Layouts.cs` | `490a10d596f398b713f8a06b409bfe20d1631d8937127d93e60615930800672d` |
| file | `plugin/ShimmyBridge/Handlers.MText.cs` | `10de798d91b6573cfe8a3f07db0348f591f76b2f1850c035ce33f16a8ffea85f` |
| file | `plugin/ShimmyBridge/Handlers.Markup.cs` | `b8503105e9e4cb61832c4787261a7e715747310cb457aea0ab48ee51a0e41207` |
| file | `plugin/ShimmyBridge/Handlers.NamedPageSetup.cs` | `2b89c1ff4886ff428c64c2af63d4f7524964567cea740e42b877ab0b8d667e61` |
| file | `plugin/ShimmyBridge/Handlers.NewDrawing.cs` | `292ecab494ddf045d4379bed24e4419349e77618d51a583fee1d3e4fc22ee993` |
| file | `plugin/ShimmyBridge/Handlers.PageSetup.cs` | `80aebe089774b7147e11149cbf2f106a447fa8bd4be0fa4a36a33caafd0543e8` |
| file | `plugin/ShimmyBridge/Handlers.Plot.cs` | `b81ef6151afc6bb7c009a7a6952a4a29e11231d27071a4487706b788995a0160` |
| file | `plugin/ShimmyBridge/Handlers.Shapes.cs` | `fdde6f7e4f22779ebe80e7844be2201559f387fdb819806145c952d1cebc3f36` |
| file | `plugin/ShimmyBridge/Handlers.Sheet.cs` | `9b47ecba46800117c3b02dddb3bd2f81b2a74ba170a8c3baadcd46064c8fc6c9` |
| file | `plugin/ShimmyBridge/Handlers.SheetOutline.cs` | `1f277cfb9c13b6f4e0eac3e8c3275d7ac3acca83eceda88ab2583c4c9b4ee393` |
| file | `plugin/ShimmyBridge/Handlers.SheetText.cs` | `92a75a14461c597d8344a630cbe5f126e732082eae9fab6aa3663f1a76a7d78e` |
| file | `plugin/ShimmyBridge/Handlers.cs` | `1298da2b988a846a0a4086cf2515b117414b90ede3787214a5d38463a11677f8` |
| file | `plugin/ShimmyBridge/Log.cs` | `00f37e80a17d35c2a47922351e79c1c282532c7d10835e9f1fbaa64162366496` |
| file | `plugin/ShimmyBridge/Plugin.cs` | `b98fe0c0f563cd0c2e00ac42eb6d8dfdec95b43f58cd814b7575203db59414b3` |
| file | `plugin/ShimmyBridge/ShimmyBridge.csproj` | `c59da6968e2c3c3bd44d43fc5d098d2826d34a6793459067bb6b17b262921e97` |
| file | `pyproject.toml` | `d08ecf5abef959ff1d0e5815f5c11582e4f6e8af3eaa6191586ae62eee49276a` |
| file | `quick_start.bat` | `12bff6dcaf71de3bb7fd2cac6941c34a37df0c2ab18fbb72d3c33f93d83a21de` |
| file | `research/autocad_mcp_references.md` | `79355af323be6e8347eba9a9772e99257bcc15a70cc9a8e36e376f8be1ea3836` |
| file | `schematic.md` | `8eb1b9f07883a159bfcd04f7c5bcc37999846cab535aaf39853db496ca1c4592` |
| file | `security/hash_check.py` | `b859d5a12b6748c1410082a6436d5f09eba68d0866c1328dc389c6f1475d9af7` |
| file | `server/shimmy_acad/__init__.py` | `192c9de7fd017abbf3248fc85c1f738f8f0d4dc90cc36ba944271d212665b475` |
| file | `server/shimmy_acad/__main__.py` | `f62b759b2fe633bc41a4387bf504a2ec502f643dd5922dc64053c9203670ff3b` |
| file | `server/shimmy_acad/bridge_client.py` | `5f9c662411acd0d6629c51a662686ff60293e8a6cdf76c66d4e5e8641f8bd890` |
| file | `server/shimmy_acad/guide.py` | `a2dba4be81e409fd2f3da20304e3f92970a9cff15d3307d27bd226dfe93a9b3b` |
| file | `server/shimmy_acad/guide_runner.py` | `7b18ea88a999ce50a6807c10d352888f6a2f0ff95a32f29247f59ef77302e816` |
| file | `server/shimmy_acad/guide_sheets.py` | `c616e7d33661cf4ebfa3f78ac021fbe5aa3b5918cccfaa229105f31a337a6088` |
| file | `server/shimmy_acad/log.py` | `2c510393a3f89f2c75cbb0b1820a6056ff4eb814ebb966313f9e52dce20dd947` |
| file | `server/shimmy_acad/policy.py` | `626347306e146b70f9f17998cfad64d6645ed6837594ec94fa23cd52db8a0190` |
| file | `server/shimmy_acad/server.py` | `dd61aac3be83fbb8d57f3e8ab121661325ca7e277ad812915011e263e8f15dd9` |
| file | `server/shimmy_acad/sheet.py` | `2488050d8a946d3646819cd5cacf43f694e1d1c3e7cff27a582602b47b33e350` |
| file | `skills/Skills.md` | `8a42035d4b2f93445567583bee592ed9c0f3f41ef9c174b9e467e3d05f056794` |
| file | `skills/shimmycad-connect/SKILL.md` | `2d5205dd25b3458fc03f93d8ff7bf15e2f39e211324aef9f1e699a805007baae` |
| file | `skills/shimmycad-drafting/SKILL.md` | `24d0a48adb4203309715218ed57df277f9263ebd5bed5672f2e8b2afe1df0ef1` |
| file | `skills/shimmycad-guide-build/SKILL.md` | `7922488f2a48dff1b945ffa32b09dff3f04d40221b5e50fc2b3c64ae85dd4f76` |
| file | `skills/shimmycad-sheets-and-plot/SKILL.md` | `ff21fde8b1446954a20c8d1b3c34a202f5abb11d8a591f09839ba52f93988801` |
| file | `tests/fixtures/synthetic_logo.png` | `ad3863ebd9ca0b2c08c77924c10cd6060b8e8f2273950b72c683aa8bc5752258` |
| file | `tests/fixtures/synthetic_plan.pdf` | `9ef253539d5a0998ed97db2fc492b2d1bafc6e433faa4739d5ec8dbda795989f` |
| file | `tests/live_suite_2027.py` | `1c278412d86007cddda67ce1b70a5f14dd4269e67461e49c5273d3a221a48e76` |
| file | `tests/probe.py` | `72136f15b7269c22096d8250c5f822cf1c7b448b69cb496779b6dc277aef805e` |
| file | `tests/probe_cases.json` | `93c840ee0e69e990b98b5388c1465b23beac9744806440143b6f5381ee5232ed` |
| file | `tests/render_from_results.py` | `7493d08f13eb3eb38db0f24223e2728a153e6203d9b28cf89a1b7f153b0eb9c5` |
| file | `tests/test_bridge_and_tools.py` | `9254a9babc40956955395380f0584705ff0748e9502a77e0893833e604d30c7d` |
| file | `tests/test_build_tools.py` | `8628218a3f72ba89205f4848917a8ea54881f94ac39a63c8e5e079d27d55f185` |
| file | `tests/test_change_text.py` | `f43ab552851465ceccedc06d8f524b2b97c216f761241686bf03d9c7bc0ec23b` |
| file | `tests/test_error_messages.py` | `e10e19731b649bbf0df08b8db851f7cfe7afd6fa67c08300a061f37fddd99054` |
| file | `tests/test_guide_runner.py` | `1b62f497beee2d788848694e250910dfb5f5b4c8621dc683b56193f4f33684b0` |
| file | `tests/test_guide_sheets.py` | `cd1b1c76aca941d21c8c91d227ac0af73c2c2dc27baee45652224ad2a3f64731` |
| file | `tests/test_mtext.py` | `78b5c738efe9a6a1e1b33b5ca3546824c0ae1ce56f83edd42a6051b96bd148b1` |
| file | `tests/test_new_commands.py` | `52f0540792f8f379111b0eae1950d9a45ded94fbcf785b7bfdeb69fd87038d01` |
| file | `tests/test_page_setup.py` | `e4e68ae3dd41b82dd1bd59ea790334e57293244269334bc79c2b91cea6174f81` |
| file | `tests/test_policy.py` | `9d7657665ec03a589afc63678f26294eafb65a087e22aa598dc7733640977494` |
| file | `tests/test_sheet_text.py` | `9d7507a98fea74634442d447e4b3dc671d83ca6d6d1d402288f5182aa91835ce` |
| file | `tests/test_v02.py` | `62453b3a545f3b804d0c3c58d6fdf196f0352990492fc5687cb310eccaa8de14` |
| file | `tests/test_v04.py` | `f85f3b56c67198848ff2fb9f3b3434018493455e15b638b42341fc92722b38d3` |
| file | `todo.md` | `6bb1baa6d7217b1214386fc48b805bc736eca21bdd93ced687ea96e487a5666d` |
| file | `tools/generate_guide_v4.bat` | `0962b0f0ec6c865e9690ecdf249025d5748a97e05601460f063c7f427bdd9c34` |
| file | `tools/guide_cells.py` | `fb178223cef465d7635a807372e1166fce00c5b7ce784cc3f3c88cb57782982d` |
| file | `tools/guide_review.json` | `df60be8d9ac15fd5508e2f466dad600d92fcdcbee36fe5ff08fe5ca97dca3dae` |
| file | `tools/guide_samples.py` | `947d4d5854945f2fc569625563f9138980b4b9bf974c57d1b71c410c1f935cb4` |
| file | `tools/guide_v5_content.json` | `c882207921b5362eb63e7ddc9ad5551dc99fc2cce3b961db4e4eadeee84016af` |
| file | `tools/guide_v5_layers.json` | `489a8bb2b02e872b4f06916020f53aec888efda06269b7f0eb283c6cc02e7a17` |
| file | `tools/make_guide_dwg_v3.py` | `32328cb6d324ba62abd478c61ad22ec313c78d02c5c72da655aa597f3cd7a0f0` |
| file | `tools/make_guide_dwg_v4.py` | `e2f8686b0214d1614799b61431f1f9ac08e88a271d588a54e978672306c2d9a9` |
| file | `tools/make_previews.py` | `37544a5b27eb323bd50e9b43f6c1594f53956a5bf6b572eb647c74fe8f12fda1` |
| file | `tools/make_release.py` | `b59a7cb6d8d4985fe471c2abf41d0cfc148271e84d1ae3ecaeef0a101048d0af` |
| file | `tools/make_site.py` | `14ba5bf3a17527dbdc861021200cced9fdace99cdd1bdcfe6d6c7982ee2ae283` |
| file | `tools/reload_cad.bat` | `ba8dade91c06006baa3a09a1b4eeef88b7cc02cc470719cb7d04c6caa0f3faa1` |
| file | `tools/reload_cad_2026.bat` | `013e49c8534d80a1455a1e20d7fb7ad58ce65d08a724a5422c21e84f9f66b188` |
| file | `tools/reload_cad_2027.bat` | `0eeaea9e810c0d133b92fae9f7dcb5d1646cb0871125f99e95b6dceabe26550d` |
| file | `tools/tools_schematic.md` | `c804d0b27ed213f21ea99943366e8631697882b7527124f84b701c7e5234e919` |
