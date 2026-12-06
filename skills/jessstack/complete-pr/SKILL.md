---
name: complete-pr
description: Complete the PR and move the work item to the next stage in the workflow.
---

# Complete PR

Find the last mentioned pull request in this session.

If no PR is mentioned, or linked in the current transcript, or passed as an argument for this card, inform the user they need to provide the pull request they wish to complete and stop immediately.

## 1. Check the work items

Check the PR for a linked work item, or check the description for a referenced work item id. If no work item id is present anywhere in the pull request, complete the pull request according to the repo preferences and settings, and stop.

Read each work item the pull request names with your tracker tools. If there are incomplete tasks, acceptance criteria, or child work items/tasks/etc, do not complete the pull request. List each open child item with its id, name/title, and content, and stop.

## 2. Complete the pull request

Complete the pull request according to the repo preferences and settings.

## 3. Update the work items

Move each work item to its next workflow stage. I.e.: "Done", "Ready for QA", "Ready for Staging", "Validation", etc. If this is not known, ask the user what the next workflow stage is. Ensure the pull request is linked to the associated work item in the appropriate field. Leave a comment that the pull request was completed, if the work item supports comments.
