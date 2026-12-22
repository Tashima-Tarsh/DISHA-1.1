
# PlayerPoolRequest


## Properties

Name | Type
------------ | -------------
`matchId` | string
`players` | [Array&lt;PlayerPoolEntry&gt;](PlayerPoolEntry.md)
`fantasyCredits` | number
`source` | string
`observationTimestamp` | string

## Example

```typescript
import type { PlayerPoolRequest } from '@disha/api-client'

// TODO: Update the object below with actual values
const example = {
  "matchId": null,
  "players": null,
  "fantasyCredits": null,
  "source": null,
  "observationTimestamp": null,
} satisfies PlayerPoolRequest

console.log(example)

// Convert the instance to a JSON string
const exampleJSON: string = JSON.stringify(example)
console.log(exampleJSON)

// Parse the JSON string back to an object
const exampleParsed = JSON.parse(exampleJSON) as PlayerPoolRequest
console.log(exampleParsed)
```

[[Back to top]](#) [[Back to API list]](../README.md#api-endpoints) [[Back to Model list]](../README.md#models) [[Back to README]](../README.md)


