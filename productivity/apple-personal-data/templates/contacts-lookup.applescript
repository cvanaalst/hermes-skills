-- Lookup cards by name fragment; prints name | e-mail | birth date.
-- EDIT the match string before running.
-- Run on the Mac:  osascript ~/contacts-lookup.applescript
tell application "Contacts"
	set out to ""
	repeat with p in people
		try
			set n to (name of p) as string
			if (n contains "Aalst") then
				set em to "-"
				try
					set em to email 1 of p as string
				end try
				set bd to "-"
				try
					set bd to (birth date of p) as string
				end try
				set out to out & n & " || " & em & " || " & bd & linefeed
			end if
		end try
	end repeat
	return out
end tell
