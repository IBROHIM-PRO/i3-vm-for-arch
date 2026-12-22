-- Follow the desktop design (theme.py): tokyonight with the design's colours.
-- Delete this file's contents (keep the file) to choose a colorscheme yourself.
local file = vim.fn.expand("~/.local/share/i3-themes/apps/nvim.lua")
if vim.fn.filereadable(file) == 0 then
  return {}
end
vim.g.i3_design = 1

return {
  {
    "folke/tokyonight.nvim",
    opts = {
      style = "night",
      cache = false, -- the colours change while the style's name does not
      on_colors = function(c)
        local ok, colours = pcall(dofile, file)
        if ok then
          for name, value in pairs(colours) do
            c[name] = value
          end
        end
      end,
    },
  },
}
