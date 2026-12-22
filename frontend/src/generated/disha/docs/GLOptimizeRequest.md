
# GLOptimizeRequest


## Properties

Name | Type
------------ | -------------
`matchId` | string
`numLineups` | number
`creditCap` | number
`objective` | string

## Example

```typescript
import type { GLOptimizeRequest } from '@disha/api-client'

// TODO: Update the object below with actual values
const example = {
  "matchId": null,
  "numLineups": null,
  "creditCap": null,
  "objective": null,
} satisfies GLOptimizeRequest

console.log(example)

// Convert the instance to a JSON string
const exampleJSON: string = JSON.stringify(example)
console.log(exampleJSON)

// Parse the JSON string back to an object
const exampleParsed = JSON.parse(exampleJSON) as GLOptimizeRequest
console.log(exampleParsed)
```

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


