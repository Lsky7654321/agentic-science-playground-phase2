# paper2deck

论文转学术 PPT：evidence.json 证据映射 + outline.json 大纲 + 模板化可编辑 pptx + deckcheck 自检。

    python3 scripts/deckcheck.py deck.pptx --evidence evidence.json --outline outline.json --out /app/output


编辑已有起始稿：python3 scripts/deckedit.py inspect --deck in.pptx；pply --deck in.pptx --edits edits.json --out out.pptx --log edit_log.json。

模板适配：`python3 scripts/templatefit.py probe --pptx t.pptx`；`fit --template t.pptx --deck d.pptx --out fitted.pptx`。