## Work items

- < Work item title > (`< full work item ID >`)

## Summary

< 1 to 4 sentences: what the change does and why. >

< Visuals from `visualize-pr`, each next to the sentence it supports. Delete this line when the change needs no visual. >

## Evidence

- **Before:** < Screenshot, or the test or command output, before the change. For new behavior, write "None: new behavior." >
- **After:** < Screenshot, or the test or command output, after the change. >

< For a frontend change, the manual test steps as a numbered list. Delete this line for other changes. >

## Merge risk: < low / medium / high >

### Alignment

**Verdict:** < poor ⚠️ / decent 👀 / good ✅ >

< Each gap that raises the risk, as a bullet. Delete this line when there is none. >

### Impact

**Verdict:** < large ⚠️ / medium 👀 / small ✅ >

< What the change touches, and who would notice if it broke. >

### Verification

**Verdict:** < poor ⚠️ / decent 👀 / good ✅ >

< Each gap in the evidence, as a bullet. Delete this line when there is none. >

### Rollback cost

**Verdict:** < high ⚠️ / medium 👀 / low ✅ >

1. < Revert this pull request on the target branch. Name the branch. >
2. < Each step that a revert does not undo, such as a migration, a data change, external state, or a shipped release. Delete this line when there is none. >

### Error detection

**Verdict:** < poor ⚠️ / decent 👀 / good ✅ / N/A ✅ >

< How a failure in production would show, and who would see it first. >
