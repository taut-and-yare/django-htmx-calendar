"""Actions a permission policy decides on."""

ACTION_VIEW = "view"
ACTION_ADD_EVENT = "add_event"
ACTION_EDIT_EVENT = "edit_event"
ACTION_DELETE_EVENT = "delete_event"
ACTION_PUBLISH_EVENT = "publish_event"
ACTION_APPROVE_EVENT = "approve_event"

WRITE_ACTIONS = frozenset({
    ACTION_ADD_EVENT,
    ACTION_EDIT_EVENT,
    ACTION_DELETE_EVENT,
    ACTION_PUBLISH_EVENT,
    ACTION_APPROVE_EVENT,
})
