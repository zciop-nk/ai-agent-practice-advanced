
export function prepareCitations(answer, sources) {
  const text = typeof answer === "string" ? answer : "";
  const list = Array.isArray(sources) ? sources : [];
  const ids = new Map();

  list.forEach((source, index) => {
    if (typeof source?.id === "string" && !ids.has(source.id)) {
      ids.set(source.id, index + 1);
    }
  });

  let prefix = "RAGCITATIONX";
  while (text.includes(prefix)) prefix += "X";

  const markers = [];

  const markdown = text.replace(
    /\[(?:(?:출처(?:\s*ID)?\s*[:：])\s*([^\]\r\n]+)|([a-fA-F0-9]{32,}:\d+:\d+))\]/g,
    (_, group, bare) => {
      const parts = (group || bare).split(/[,，;；]/);
      const tokens = [];

      for (const part of parts) {
        const value = part.trim().replace(/^`+|`+$/g, "").trim();
        const index = ids.get(value);

        if (index !== undefined) {
          if (!tokens.includes(index)) tokens.push(index);
        } else if (!tokens.includes(null)) {
          tokens.push(null);
        }
      }

      const marker = `${prefix}${markers.length}END`;
      markers.push(tokens);
      return marker;
    }
  );

  return {markdown, prefix, markers};
}

export function citationPlugin(prepared, anchorPrefix) {
  return function plugin() {
    return function transform(tree) {
      const pattern = new RegExp(
        `(${prepared.prefix}\\d+END)`, "g"
      );

      function visit(node) {
        if (!Array.isArray(node.children)) return;

        node.children = node.children.flatMap(child => {
          if (child.type !== "text") {
            visit(child);
            return [child];
          }

          return child.value.split(pattern).flatMap(part => {
            if (!part) return [];

            if (!part.startsWith(prepared.prefix)) {
              return [{type:"text", value:part}];
            }

            const i = Number(
              part.slice(prepared.prefix.length, -3)
            );

            const tokens = prepared.markers[i];

            if (!tokens) {
              return [{type:"text", value:part}];
            }

            return tokens.flatMap((index, j) => {
              const items = j ? [{type:"text", value:" "}] : [];

              if (index === null) {
                items.push({
                  type:"text",
                  value:"(인용 확인 불가)"
                });
              } else {
                items.push({
                  type:"link",
                  url:`#${anchorPrefix}-source-${index}`,
                  data:{
                    hProperties:{
                      className:["answer-citation"]
                    }
                  },
                  children:[{
                    type:"text",
                    value:`[${index}]`
                  }]
                });
              }

              return items;
            });
          });
        });
      }

      visit(tree);
    };
  };
}
