-- Database connections for vim-dadbod-ui (<leader>D).
-- Local PostgreSQL through the Unix socket: the Linux user logs in as the
-- role of the same name (peer auth), so no password is stored here.
-- Add more with :DBUIAddConnection (saved outside this repo), or per project
-- in a git-ignored .lazy.lua that sets vim.g.dbs.
vim.g.dbs = vim.g.dbs or {
  { name = "postgres (local)", url = "postgresql:///postgres" },
  { name = "mydb (local)", url = "postgresql:///mydb" },
}
vim.g.db_ui_use_nerd_fonts = 1
vim.g.db_ui_show_database_icon = 1

return {}
