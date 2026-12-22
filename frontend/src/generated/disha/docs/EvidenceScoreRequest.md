
# EvidenceScoreRequest


## Properties

Name | Type
------------ | -------------
`ruleVersion` | string
`matchFormat` | string
`role` | string
`appearance` | string
`stats` | { [key: string]: number; }
`dismissed` | boolean
`evidenceSource` | string

## Example

```typescript
import type { EvidenceScoreRequest } from '@disha/api-client'

// TODO: Update the object below with actual values
const example = {
  "ruleVersion": null,
  "matchFormat": null,
  "role": null,
  "appearance": null,
  "stats": null,
  "dismissed": null,
  "evidenceSource": null,
} satisfies EvidenceScoreRequest

console.log(example)

// Convert the instance to a JSON string
const exampleJSON: string = JSON.stringify(example)
console.log(exampleJSON)

// Parse the JSON string back to an object
const exampleParsed = JSON.parse(exampleJSON) as EvidenceScoreRequest
console.log(exampleParsed)
```

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


