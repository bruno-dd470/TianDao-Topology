-- nbsp.lua (v3) : espaces insécables françaises pour le flux Pandoc -> LaTeX
--
-- 1) Les ~ du texte courant deviennent des espaces insécables U+00A0.
-- 2) Une espace ordinaire (ou un saut de ligne du source) devant
--    ; : ! ? % ou »  -> espace insécable.
-- 3) Une espace ordinaire après « -> espace insécable.
--
-- Dans le PDF, babel-french reconnaît ces U+00A0 (\unskip) et les
-- remplace par SA propre espace protégée : fine avant ; ! ?, pleine
-- avant :, jamais de double espace, jamais de signe orphelin.
--
-- Les blocs de code, spans de code et maths ne sont pas affectés.
--
-- Usage : pandoc doc.md --lua-filter=nbsp.lua -o doc.tex ...
-- (Si votre pandoc est très ancien et rejette \u{00A0}, remplacez-le
--  par '\194\160', les octets UTF-8 de U+00A0.)

local PUNCT = ';:!?%'
local NBSP = '\u{00A0}'
local OPENQ = '\u{00AB}'  -- « (2 octets en UTF-8)
local CLOSEQ = '\u{00BB}' -- » (2 octets en UTF-8)

local function fix_str(el)
  el.text = el.text:gsub('~', '\u{00A0}')
  return el
end

function Str(el)
  return fix_str(el)
end

function Inlines(inlines)
  for i = 1, #inlines - 1 do
    local a, b = inlines[i], inlines[i + 1]
    if a.t == 'Space' or a.t == 'SoftBreak' then
      -- espace devant ; : ! ? % ou » -> insécable
      if b.t == 'Str' and (PUNCT:find(b.text:sub(1, 1), 1, true)
                           or b.text:sub(1, 2) == CLOSEQ) then
        inlines[i] = pandoc.Str(NBSP)
      end
    elseif a.t == 'Str' and (b.t == 'Space' or b.t == 'SoftBreak')
           and a.text:sub(-2) == OPENQ then
      -- espace après « -> insécable
      inlines[i + 1] = pandoc.Str(NBSP)
    end
  end
  return inlines
end
