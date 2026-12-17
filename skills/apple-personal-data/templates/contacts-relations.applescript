-- Dump every Contacts card that carries relationship fields.
-- Run on the Mac:  osascript ~/contacts-relations.applescript
tell application "Contacts"
	set out to ""
	repeat with p in people
		try
			set rn to related names of p
			if (count of rn) > 0 then
				set s to ""
				repeat with r in rn
					set s to s & (label of r) & "=" & (value of r) & "; "
				end repeat
				set em to "-"
				try
					set em to email 1 of p as string
				end try
				set out to out & (name of p) & " || " & s & " || " & em & linefeed
			end if
		end try
	end repeat
	return out
end tell
