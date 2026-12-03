import { Controller } from "@hotwired/stimulus"

const SIZE_LIMIT = 50_000_000

export default class AttachmentsController extends Controller {
	static targets = ["picker", "items", "row", "empty", "filled", "error", "template"]

	pick() {
		this.pickerTarget.click()
	}

	add() {
		let firstStemField = null
		for (let file of this.pickerTarget.files) {
			let row = this.templateTarget.content.firstElementChild.cloneNode(true)

			// Copy the files the user selected with the hidden file picker to the
			// hidden file input in the new row using `DataTransfer`.
			let transfer = new DataTransfer()
			transfer.items.add(file)
			row.querySelector("input[type=file]").files = transfer.files

			// Copy the file name and metadata to the relevant elements in the new row.
			let stemField = row.querySelector("input[type=text]")
			stemField.value = stem(file.name)
			row.querySelector(".pin-attachment-meta").textContent =
				`${fileType(file.name)} · ${fileSize(file.size)}`

			this.itemsTarget.append(row)
			if (firstStemField === null) {
				firstStemField = stemField
			}
		}
		this.pickerTarget.value = ""
		this.updateVisibility()

		if (firstStemField !== null) {
			firstStemField.select()
		}
	}

	remove(event) {
		event.currentTarget.closest("li").remove()
		this.updateVisibility()
	}

	ensureWithinSizeLimit(event) {
		if (this.totalSize > SIZE_LIMIT) {
			event.preventDefault()
			this.errorTarget.hidden = false
		} else {
			this.errorTarget.hidden = true
		}
	}

	updateVisibility() {
		let hasFiles = this.rowTargets.length > 0
		this.itemsTarget.hidden = !hasFiles
		this.emptyTarget.hidden = hasFiles
		this.filledTarget.hidden = !hasFiles
		if (this.totalSize <= SIZE_LIMIT) {
			this.errorTarget.hidden = true
		}
	}

	get totalSize() {
		let total = 0
		for (let input of this.itemsTarget.querySelectorAll("input[type=file]")) {
			total += input.files[0].size
		}
		return total
	}
}

function stem(filename) {
	let dot = filename.lastIndexOf(".")
	if (dot > 0) {
		return filename.slice(0, dot)
	} else {
		return filename
	}
}

function fileType(filename) {
	let dot = filename.lastIndexOf(".")
	if (dot > 0) {
		return filename.slice(dot + 1).toUpperCase()
	} else {
		return "File"
	}
}

function fileSize(size) {
	if (size < 1_000) {
		return `${size} B`
	} else if (Math.round(size / 1_000) < 1_000) {
		return `${Math.round(size / 1_000)} KB`
	} else {
		return `${(size / 1_000_000).toFixed(1)} MB`
	}
}
