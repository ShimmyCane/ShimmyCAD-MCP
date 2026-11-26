# Hash check

Written by `security/hash_check.py`. Do not edit by hand.

Recorded 2026-11-25 17:49. 129 published files. This record leaves itself out.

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
| 0.2.3 | 1,201,161 | `1f7e160c90387ebfe90719dc21e17afb69c6d567cf4d10a51171067ef04284f3` | kept |
| 0.2.2 | 1,231,226 | `e3e16b4dea34009cc519da50331e76bd62683df8c1601aa75b267eaba211d979` | not retained |
| 0.2.1 | 1,105,368 | `0a6a05c1798739047c5a835704a4a183577d4081c19f9b4958005c9f87bc65cc` | not retained |
| 0.2.0 | - | `28cc3c3723802ab85d4d71746a2e4ef485f48cd823c65ad55b3f35d85135dd13` | not retained |

`not retained`: the zip is no longer in `downloads/`. Its value stays here, so that a recovered copy can be checked.

## Folders

One value per folder, covering every published file below it. `.` is the whole project.

| Folder | Files | SHA-256 |
|---|---|---|
| `.` | 129 | `152200d0239fa5b34243ebf0ff8326e1f7a53c1f26f7034f33e5c56c093af77d` |
| `Template` | 1 | `bc80c96f5b5798cfa493b65052f64147d476a7c3d3e09988508e0e61c1719bd1` |
| `assets` | 9 | `ca379c6055fb9446a95015dd70aebdcbf3c305176873a702b8478a75205754f3` |
| `assets/site` | 9 | `ca379c6055fb9446a95015dd70aebdcbf3c305176873a702b8478a75205754f3` |
| `assets/site/fonts` | 7 | `7ca346729d65ddfe4bf788fbbfea7bbd11865ef83ca1d3d6db4b66bb66fa6a54` |
| `docs` | 4 | `60bcc959bd92bd92c3963e78c3e1b613a1b5da8ff11b79cf37b9e5b6b7014ceb` |
| `downloads` | 1 | `418169bda9b5aee13a91a2e408e4f6bbf8f1e7a977f262afa4ac675b6ee7ce55` |
| `library` | 1 | `9773b352678237b2511c50a949f33aac86d330d975545bd52dbcc7b16a5d124d` |
| `packaging` | 5 | `9df69a7d0875ff64d952c14fbee418be39d5c4dcf28e368f6bf4a27a8bd110a5` |
| `packaging/mcpb` | 3 | `1f7ff4952c8a14296cf0b42cd940e09f352bf13cc2c15d0961998db96dcba779` |
| `plugin` | 39 | `fc9ac79ec707dcc0d7e20b649f42ebb76fac737352941fafcf6149d4c25b97f4` |
| `plugin/ShimmyBridge` | 39 | `fc9ac79ec707dcc0d7e20b649f42ebb76fac737352941fafcf6149d4c25b97f4` |
| `research` | 1 | `49d92d986b18d6802a4e8e0e7503868fbeb3d82fbfa66046c586092c81e04a52` |
| `security` | 1 | `6ef54bb7137715cbe3d2e74402bd7f98f45eb4c968e31d06babec2669cc4530c` |
| `server` | 11 | `b0a8688e55975663061398380225524ed473e431c00ff6b69ffefde580e35f62` |
| `server/shimmy_acad` | 11 | `b0a8688e55975663061398380225524ed473e431c00ff6b69ffefde580e35f62` |
| `skills` | 5 | `32a4db2b46787213feef0b8646c976e7ca27d665323db83520327713e4b565a0` |
| `skills/shimmycad-connect` | 1 | `e0b6129bebff5167d816fbd77c6c764de923e2cd208ed948bebce8f67f443ee9` |
| `skills/shimmycad-drafting` | 1 | `7e6828b7fbd0d92cadb8d8e730c3ec8ad7e19e1813584626d71f2d2a85eb4ed5` |
| `skills/shimmycad-guide-build` | 1 | `57680617fbf560016b0b99a3a49bffd2b93a86cbb43cf87cfad02b890974f345` |
| `skills/shimmycad-sheets-and-plot` | 1 | `9cd30f3f1d4ab05f1de495a8572d9578681d35b49f6c759922e2b37246b1bc31` |
| `tests` | 23 | `a997b970daaf657f91c7cc4cdab10813d7a675e4915e3b2b510b5270376d4b1e` |
| `tests/fixtures` | 2 | `bb6bae7084bc0518d81c3bd7fb8346d945e882b36b7d2a54a4e534cd48ebbd07` |
| `tools` | 14 | `a689090f1160e907ba3354067fbc7acf4b1516aa5f81e610032282b3c7d83cec` |

## Files

| Type | File | SHA-256 |
|---|---|---|
| file | `.gitattributes` | `8a3a331d5aa581eae49466fd7a12cc13431d88822e1b63ed1f87ccd70cb3cf21` |
| file | `.gitignore` | `1e8ab253251b1118dca93736d0b71278e6b28ea09d63622803e0d72567883c61` |
| file | `.nojekyll` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| file | `CHANGELOG.md` | `bfe360e6f25f02d88f4f26254f6e8a325a24e7e80a807f842c447299ccd6da68` |
| file | `CLAUDE.md` | `b0af13a48deb72280fc73dd39c91dec2920204937f342c2dd8c930f74c3e91ad` |
| file | `LICENSE` | `2681afc33bc3738b98a3190cd2c9036cec989938b029ff50b53c782365d646cc` |
| file | `README.md` | `496ed580d2858aeacdb26aef9551328e17ecdc8f974f22fed9bf6789f3670429` |
| file | `Releases.md` | `561b79e677ce3aaab353a8d7fcaa3aac1ebc9bd8d55a18fede902568c311bcea` |
| file | `SECURITY.md` | `66d5411a23109443deb879584945ab48b3e21fcb98345cb4f4742038e83f2e57` |
| file | `Template/MCP Guide - Latest.pdf` | `89b508f1401098d221cefc62bc5255b09659abdb7b6926039699ac8c0b9460b5` |
| file | `assets/site/fonts/BarlowCondensed-normal-600.woff2` | `215a93c696f442034a46fbb382958f753fda60e30490683aeea6b235fcbb2b66` |
| file | `assets/site/fonts/IBMPlexMono-normal-400.woff2` | `7ced53420784c93cecccb7c27237594f0e41e5a7990581565f0aef8eda9e9d2f` |
| file | `assets/site/fonts/IBMPlexMono-normal-600.woff2` | `cecb8f0bc58b996a828bc0a23e2814e4acec33f0f531adf565c0248e242061e1` |
| file | `assets/site/fonts/Newsreader-italic-400.woff2` | `2bf0dbb1a4a052fffcc447bdab56b12049ee804a8a0d1ee04f5e76a6ab89166a` |
| file | `assets/site/fonts/OFL-barlowcondensed.txt` | `186d750eb496a4c17a76385f82be6aea2ac1cf2de074a811d63786cf374ea73f` |
| file | `assets/site/fonts/OFL-ibmplexmono.txt` | `37784b44044a4ffd9256702b7c0982c37e5c8887ba90c6dca0479aea93dc898d` |
| file | `assets/site/fonts/OFL-newsreader.txt` | `fdfad38143ec470553cae82a1e45320bdd1b9ec70415d37bd0171051d8a4ded8` |
| file | `assets/site/site.css` | `cac88f3391e7c431a79080d158221010ae4d5b554fa0b53ea1bbdfce3aca763e` |
| file | `assets/site/site.js` | `b43bfc6bd2a1ca7f8cb5d93c286e8e445403317cb4881a8b97a331821a743cda` |
| file | `docs/HISTORY.md` | `bfdc99c937079eb71685f619c732e5ef3e85acf6f8cad928d3f97f7eb8810283` |
| file | `docs/TOOLS.md` | `28fcb3bb9cf13db8d73622ee50c529ea5726cbb99ccb4a8f0a6f33cd42ecc0ff` |
| file | `docs/TROUBLESHOOTING.md` | `cedf81e5d3673a05c264479352407aea0e661d03ced03f86c3462fbd66305d3c` |
| file | `docs/USER_GUIDE.md` | `00a6e34736dbd31665c09ba27de370a9c367a5b940a052b16947d374dec2a85d` |
| file | `downloads/ShimmyCAD-MCP-0.2.3.zip` | `1f7e160c90387ebfe90719dc21e17afb69c6d567cf4d10a51171067ef04284f3` |
| file | `index.html` | `eff957581978da70bb31895d03ab8d2e2962255d5825d7147a704acabd2b3ea6` |
| file | `library/README.md` | `7de266b81369e69ced16fa7e6a681f268c5809cc422c94b6fe67e82f811eccf3` |
| file | `packaging/1 Install AutoCAD plugin.bat` | `bcda8da2ce661a674cad9415618ba5fb28c7a0f9783c100dc4e97ad2f8809a59` |
| file | `packaging/Uninstall AutoCAD plugin.bat` | `85b5430bd9dc68f646d5f38d302953554621610aee83ed067e184cfc2909f191` |
| file | `packaging/mcpb/manifest.json` | `e6e9bb9c4f792a6f0b5adfaca4fd3c51370c184ff0abb1dee7c880512b8aae43` |
| file | `packaging/mcpb/pyproject.toml` | `f9fb562813803fb45bd79fe1a0caf1c52ed298f68d32c286b256f1fcf0de29d7` |
| file | `packaging/mcpb/run.py` | `fb8112d04aff9fceb11c8b22604e8136b169fa53aab2b48918ac3b74f101d74e` |
| file | `plugin/ShimmyBridge/BridgeServer.cs` | `97c5660888c88626d661a15ec7131e790fd5f79852e00ff72bcb5ffbca4a5d6d` |
| file | `plugin/ShimmyBridge/Handlers.Blocks.cs` | `e5e3490d29be20da2bb2b120cfb0d8a40ae8c4f099a1756df50346427cc32e0f` |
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
| file | `plugin/ShimmyBridge/Handlers.Diagnostics.cs` | `22744684eac330acfce324897dd7ded3a391044dbc64eeb3ab08749b6657919c` |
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
| file | `plugin/ShimmyBridge/Handlers.cs` | `b440bb875e37c525dbdb1fe5b057b15dc5442cfa18f1e09222d2b952b3d8830f` |
| file | `plugin/ShimmyBridge/Log.cs` | `00f37e80a17d35c2a47922351e79c1c282532c7d10835e9f1fbaa64162366496` |
| file | `plugin/ShimmyBridge/Plugin.cs` | `b98fe0c0f563cd0c2e00ac42eb6d8dfdec95b43f58cd814b7575203db59414b3` |
| file | `plugin/ShimmyBridge/ShimmyBridge.csproj` | `7043f6980d34903cef40546e293fa51ad85060b71a145bf51f6ed0910662e043` |
| file | `pyproject.toml` | `1d151a33d360d163f50c2a6a077f5ff6a1c51736848f81b00425a50483fa0391` |
| file | `quick_start.bat` | `dd64c1bd8083e54bbe577600743b91cf3c29c6bfd6b534e701f930547c48e34e` |
| file | `research/autocad_mcp_references.md` | `79355af323be6e8347eba9a9772e99257bcc15a70cc9a8e36e376f8be1ea3836` |
| file | `schematic.md` | `4da8b9c37ba42935c558057f5555e7f46b9b8b4ba618e1a055a3ab15f7048ad5` |
| file | `security/hash_check.py` | `6a0d757821255238194b8894de8aa1be2e164b6159d8e8fed9c4477bde9eeaf6` |
| file | `server/shimmy_acad/__init__.py` | `f0142009a3b2aa9cf2443de04c21dcbce1ec71edb9a527b42cd62f5f203d4d0e` |
| file | `server/shimmy_acad/__main__.py` | `f62b759b2fe633bc41a4387bf504a2ec502f643dd5922dc64053c9203670ff3b` |
| file | `server/shimmy_acad/bridge_client.py` | `5f9c662411acd0d6629c51a662686ff60293e8a6cdf76c66d4e5e8641f8bd890` |
| file | `server/shimmy_acad/guide.py` | `fdfe74f0b6e6ac0c021f08a3513371ea73ce56d59ad3844d15f3b875c1a2c130` |
| file | `server/shimmy_acad/guide_runner.py` | `b2be9d7e3c010368d5902d15b2f7d95607025becdf685daf3270d4919d9242d1` |
| file | `server/shimmy_acad/guide_sheets.py` | `20f74ac0c52899a7b61e9312508d8968fe4abbcb27723ea05f66939091a3d18b` |
| file | `server/shimmy_acad/log.py` | `2c510393a3f89f2c75cbb0b1820a6056ff4eb814ebb966313f9e52dce20dd947` |
| file | `server/shimmy_acad/policy.py` | `2b75eec452758f85daac93677e4f9195a7e89f99d02de972c85723bae52a23d5` |
| file | `server/shimmy_acad/projects.py` | `b775da9c269fd59376d4b46fbe68c605ed9ad35e990e3da30988c15257db8458` |
| file | `server/shimmy_acad/server.py` | `39362c8630d6c547770dfd33f3a57d440f69df6b7ddc645edad7f01f6833ce8d` |
| file | `server/shimmy_acad/sheet.py` | `94b0beb64f6047851990146dbe83a4d1a58495a81aa46d84053d0ca7525eaa80` |
| file | `skills/Skills.md` | `b82bd1b8a1a98fd755d6b4de60ce0952dc033737e992081aa55adf693d1ddd8f` |
| file | `skills/shimmycad-connect/SKILL.md` | `7544ea10c2fb209da231914e00b2a6c80d68321d7258c70c9b4a2df8ed25d54f` |
| file | `skills/shimmycad-drafting/SKILL.md` | `54babf6739b7982d54dafb6059ca7a4955747e28bc8c9343e9c5a444932ac2f9` |
| file | `skills/shimmycad-guide-build/SKILL.md` | `3fbb51fec9c24ca534ae183b57c148f986ba8da34d2d69d99d8e2cb40f1e7509` |
| file | `skills/shimmycad-sheets-and-plot/SKILL.md` | `ff21fde8b1446954a20c8d1b3c34a202f5abb11d8a591f09839ba52f93988801` |
| file | `tests/fixtures/synthetic_logo.png` | `ad3863ebd9ca0b2c08c77924c10cd6060b8e8f2273950b72c683aa8bc5752258` |
| file | `tests/fixtures/synthetic_plan.pdf` | `9ef253539d5a0998ed97db2fc492b2d1bafc6e433faa4739d5ec8dbda795989f` |
| file | `tests/live_suite_2027.py` | `1c278412d86007cddda67ce1b70a5f14dd4269e67461e49c5273d3a221a48e76` |
| file | `tests/probe.py` | `72136f15b7269c22096d8250c5f822cf1c7b448b69cb496779b6dc277aef805e` |
| file | `tests/probe_cases.json` | `93c840ee0e69e990b98b5388c1465b23beac9744806440143b6f5381ee5232ed` |
| file | `tests/render_from_results.py` | `b553d9cf9be557d2e38adde9f6f57a67fbceaf14f6deb55220cccc5cd3266af7` |
| file | `tests/test_bridge_and_tools.py` | `9254a9babc40956955395380f0584705ff0748e9502a77e0893833e604d30c7d` |
| file | `tests/test_build_tools.py` | `8628218a3f72ba89205f4848917a8ea54881f94ac39a63c8e5e079d27d55f185` |
| file | `tests/test_change_text.py` | `f43ab552851465ceccedc06d8f524b2b97c216f761241686bf03d9c7bc0ec23b` |
| file | `tests/test_error_messages.py` | `d259ea9d9fd77dabbac32845d835b043ec8547483637e8cab9ab033fcbafd506` |
| file | `tests/test_guide_layers.py` | `6ad096b78bec6711798b7874e27c32784a3fa9a5f2f0da714909ad85d897b737` |
| file | `tests/test_guide_runner.py` | `1b62f497beee2d788848694e250910dfb5f5b4c8621dc683b56193f4f33684b0` |
| file | `tests/test_guide_sheets.py` | `772ba8f4bee387a4569ff00dd103c2db2ebcd67f076be0215c2f47b565ffe4a8` |
| file | `tests/test_hash_check.py` | `b0f87cabdd7e07f12794beaa471ed21ee81b8694594c5cf16afe2737c70fa6f6` |
| file | `tests/test_mtext.py` | `78b5c738efe9a6a1e1b33b5ca3546824c0ae1ce56f83edd42a6051b96bd148b1` |
| file | `tests/test_new_commands.py` | `52f0540792f8f379111b0eae1950d9a45ded94fbcf785b7bfdeb69fd87038d01` |
| file | `tests/test_page_setup.py` | `e4e68ae3dd41b82dd1bd59ea790334e57293244269334bc79c2b91cea6174f81` |
| file | `tests/test_policy.py` | `9d7657665ec03a589afc63678f26294eafb65a087e22aa598dc7733640977494` |
| file | `tests/test_projects.py` | `f7ff1c41f6ee1db20544d8f51484eeff285f63f94988889803e2333b1cb339fb` |
| file | `tests/test_save_rules.py` | `1f4318bd7ece2488f4c27a6041305da01fcca66d103809bfa2fcf98e1166f540` |
| file | `tests/test_sheet_text.py` | `9d7507a98fea74634442d447e4b3dc671d83ca6d6d1d402288f5182aa91835ce` |
| file | `tests/test_v02.py` | `62453b3a545f3b804d0c3c58d6fdf196f0352990492fc5687cb310eccaa8de14` |
| file | `tests/test_v04.py` | `f85f3b56c67198848ff2fb9f3b3434018493455e15b638b42341fc92722b38d3` |
| file | `todo.md` | `dc8658e6eff54b022cff519c7a7ea84558418c0431674890a48619d568909e21` |
| file | `tools/generate_guide_v4.bat` | `0962b0f0ec6c865e9690ecdf249025d5748a97e05601460f063c7f427bdd9c34` |
| file | `tools/guide_cells.py` | `2025f53ea302df388de5b893ddb45072d50c2c4f305479fff0ce145c4e07a15e` |
| file | `tools/guide_review.json` | `df60be8d9ac15fd5508e2f466dad600d92fcdcbee36fe5ff08fe5ca97dca3dae` |
| file | `tools/guide_samples.py` | `c50dce6266a773dc94f794f30d364adf116488a8a7272205de43e302ebc72b0b` |
| file | `tools/guide_v5_content.json` | `f32012017e248171cb04b369feabcfa1189555dc90726e5b45f36f72497c7fdc` |
| file | `tools/guide_v5_layers.json` | `489a8bb2b02e872b4f06916020f53aec888efda06269b7f0eb283c6cc02e7a17` |
| file | `tools/make_guide_dwg_v3.py` | `c452dfd3ce22e7657784b921cb18305269d1fb0ef0e61f99e5665bb0e61ed84f` |
| file | `tools/make_guide_dwg_v4.py` | `e2f8686b0214d1614799b61431f1f9ac08e88a271d588a54e978672306c2d9a9` |
| file | `tools/make_release.py` | `a820642187890468b08c3211e50a3d1b2e3d8b01bf4f8e76ff7d206aca625aa0` |
| file | `tools/make_site.py` | `38a5b8afeaf57b7ca25b592b79d23f8ea4e870e74f3ae7243f6cdba25eb6946c` |
| file | `tools/reload_cad.bat` | `ba8dade91c06006baa3a09a1b4eeef88b7cc02cc470719cb7d04c6caa0f3faa1` |
| file | `tools/reload_cad_2026.bat` | `013e49c8534d80a1455a1e20d7fb7ad58ce65d08a724a5422c21e84f9f66b188` |
| file | `tools/reload_cad_2027.bat` | `0eeaea9e810c0d133b92fae9f7dcb5d1646cb0871125f99e95b6dceabe26550d` |
| file | `tools/tools_schematic.md` | `bf0fbb9926c620b6b657002d5a6022f7e930aa75b5393d3cd7f503755f96d601` |
