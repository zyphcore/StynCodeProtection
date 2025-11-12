local inventory = {}

local function printInventory()
  if #inventory == 0 then
    print("Inventory is empty.")
    return
  end
  print("\nCurrent Inventory:")
  for i, item in ipairs(inventory) do
    print(i .. ". " .. item.name .. " (Qty: " .. item.qty .. ")")
  end
end

local function addItem()
  io.write("Enter item name: ")
  local name = io.read()
  io.write("Enter quantity: ")
  local qty = tonumber(io.read()) or 1

  for _, item in ipairs(inventory) do
    if item.name == name then
      item.qty = item.qty + qty
      print("Updated " .. name .. " quantity to " .. item.qty)
      return
    end
  end

  table.insert(inventory, {name = name, qty = qty})
  print("Added new item:", name)
end

local function removeItem()
  printInventory()
  io.write("Enter item number to remove: ")
  local idx = tonumber(io.read())
  if idx and inventory[idx] then
    print("Removing item:", inventory[idx].name)
    table.remove(inventory, idx)
  else
    print("Invalid item number.")
  end
end

local function main()
  while true do
    print("\nInventory Menu:")
    print("1. Show Inventory")
    print("2. Add Item")
    print("3. Remove Item")
    print("4. Exit")
    io.write("Choose an option: ")
    local choice = io.read()

    if choice == "1" then
      printInventory()
    elseif choice == "2" then
      addItem()
    elseif choice == "3" then
      removeItem()
    elseif choice == "4" then
      print("Goodbye!")
      break
    else
      print("Invalid choice, please try again.")
    end
  end
end

main()