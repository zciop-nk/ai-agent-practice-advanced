
import React from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {prepareCitations, citationPlugin} from "./answer-citations.mjs";

export default function AnswerMarkdown({
  id, answer, sources, anchorPrefix
}) {
  const prepared = prepareCitations(answer, sources);
  const plugin = citationPlugin(prepared, anchorPrefix);

  return (
    <div id={id} className="answer-markdown">
      <Markdown
        skipHtml
        remarkPlugins={[remarkGfm, plugin]}
        components={{
          img: () => null,
          a: ({node, href, children}) => {
            const generated = node?.properties?.className
              ?.includes("answer-citation");

            if (!generated ||
                !href?.startsWith(`#${anchorPrefix}-source-`)) {
              return <span>{children}</span>;
            }

            return (
              <a
                href={href}
                className="answer-citation"
                onClick={(event) => {
                  const target = document.getElementById(href.slice(1));
                  if (!target) return;
                  event.preventDefault();
                  target.scrollIntoView({block:"center"});
                  target.focus({preventScroll:true});
                }}
              >
                {children}
              </a>
            );
          }
        }}
      >
        {prepared.markdown}
      </Markdown>
    </div>
  );
}
