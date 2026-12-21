-- Keymaps are automatically loaded on the VeryLazy event
-- Default keymaps that are always set: https://github.com/LazyVim/LazyVim/blob/main/lua/lazyvim/config/keymaps.lua
--
-- JetBrains-style function keys, next to LazyVim's own <leader> keys
-- (<leader>d… debug, <leader>t… tests, <leader>c… code).
local map = vim.keymap.set

-- Debugger (Rider / WebStorm)
map("n", "<F5>", function() require("dap").continue() end, { desc = "Debug: start / continue" })
map("n", "<S-F5>", function() require("dap").terminate() end, { desc = "Debug: stop" })
map("n", "<F9>", function() require("dap").toggle_breakpoint() end, { desc = "Debug: toggle breakpoint" })
map("n", "<F10>", function() require("dap").step_over() end, { desc = "Debug: step over" })
map("n", "<F11>", function() require("dap").step_into() end, { desc = "Debug: step into" })
map("n", "<S-F11>", function() require("dap").step_out() end, { desc = "Debug: step out" })

-- Code
map("n", "<F2>", vim.lsp.buf.rename, { desc = "Rename symbol" })
map("n", "<F12>", vim.lsp.buf.definition, { desc = "Go to definition" })
map({ "n", "v" }, "<A-CR>", vim.lsp.buf.code_action, { desc = "Code action (Alt+Enter)" })

-- Database (DataGrip): <leader>D opens the DB UI (from the sql extra).
